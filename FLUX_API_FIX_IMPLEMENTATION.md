# Flux API 修复实施方案

## 官方 Replicate 文档信息

从 https://replicate.com/black-forest-labs/flux-2-pro 获取：

### Flux-2-Pro 特性
- 支持图像编辑和生成
- 支持最多 8 张参考图像
- 文字渲染能力极强
- 不支持负向 prompt
- 支持 JSON 结构化 prompt
- 最大输入 9 MP
- 最大输出 4 MP

### Flux 系列模型对比

| 模型 | 用途 | 特点 | 成本 |
|------|------|------|------|
| **flux-2-pro** | 图像编辑/生成 | 8 图参考、文字渲染优秀、JSON prompt | $0.045 |
| flux-1.1-pro | 艺术效果 | 单图、没有文字能力 | $0.04 |
| flux-dev | 开发测试 | 单图、低精度 | $0.025 |
| flux-schnell | 快速预览 | 生成专用、无编辑 | $0.003 |

## 当前问题

1. ✅ **已修复**：models_config.py 中 flux-2-pro 的参数映射
   - `"image": "input_images"` ✓
   - `"image_as_array": True` ✓

2. ❌ **待修复**：Agent 决策逻辑
   - orchestrate.py 中硬编码 `--model flux-2-pro`
   - 编排器应该根据任务智能选择模型

3. ❌ **待修复**：其他 Flux 模型配置
   - flux-1.1-pro 需要确认参数
   - flux-dev 需要确认参数
   - flux-schnell 不支持编辑

## 修复方案

### 方案 1: 保守方案（推荐）
- **策略**：优先使用 flux-2-pro，其他模型作备选
- **理由**：flux-2-pro 能力最强，支持 8 图参考和文字
- **成本**：略高（$0.045），但质量最好

### 方案 2: 成本优化方案
- **策略**：根据任务需求选择模型
- **规则**：
  - 需要文字渲染 → flux-2-pro
  - 需要 8 图参考 → flux-2-pro
  - 简单编辑 + 低成本 → flux-dev (如果支持)
  - 快速预览 → flux-schnell (仅生成)

### 方案 3: 灵活方案
- **策略**：Agent 完全控制，根据上下文判断
- **参数**：
  - 输入参数中添加 `--flux-model` 参数
  - Agent 基于任务复杂度判断

## 实现步骤

### Step 1: 统一 Flux 模型配置

确保所有 Flux 模型都有正确的参数映射：

```python
# Flux-2-Pro: 编辑/生成
"flux-2-pro": {
    "param_mapping": {
        "image": "input_images",  # 数组
        "prompt": "prompt",
        # ... 其他参数 ...
    },
    "image_as_array": True,
}

# Flux-1.1-Pro: 编辑（单图）
"flux-1.1-pro": {
    "param_mapping": {
        "image": "???",  # 需要确认
        "prompt": "prompt",
    },
    "image_as_array": False,  # 可能不需要数组
}

# Flux-Dev: 编辑/生成（低成本）
"flux-dev": {
    "param_mapping": {
        "image": "image",  # 不是数组
        "prompt": "prompt",
    },
    "image_as_array": False,
}

# Flux-Schnell: 仅生成（不支持编辑）
"flux-schnell": {
    "param_mapping": {
        "prompt": "prompt",
        # 不支持 image 参数
    },
    "supports_editing": False,
}
```

### Step 2: 在编排器中实现智能选择

替换硬编码的 `_run_flux_edit` 方法：

```python
def _run_flux_edit(self, input_image: str, params: Dict) -> Dict[str, Any]:
    """执行 Flux 编辑（智能模型选择）"""
    
    # Step 1: 分析任务
    prompt = params.get("prompt", "")
    image_count = params.get("image_count", 1)  # 参考图数量
    requires_text = "文字" in prompt or "text" in prompt.lower()
    
    # Step 2: Agent 决策逻辑
    flux_model = self._select_flux_model(
        image_count=image_count,
        requires_text=requires_text,
        budget_constraint=params.get("max_cost"),
    )
    
    print(f"   执行: {flux_model} (Agent 选择)")
    # ... 调用 API ...

def _select_flux_model(self, image_count: int, requires_text: bool, budget_constraint: float = None) -> str:
    """智能选择 Flux 模型"""
    
    # 规则 1: 多参考图 → 必须用 flux-2-pro（唯一支持 8 图的）
    if image_count > 1:
        return "flux-2-pro"
    
    # 规则 2: 需要文字渲染 → flux-2-pro（文字能力最强）
    if requires_text:
        return "flux-2-pro"
    
    # 规则 3: 成本敏感 → flux-dev（最便宜）
    if budget_constraint and budget_constraint < 0.03:
        return "flux-dev"
    
    # 默认：flux-2-pro（最可靠）
    return "flux-2-pro"
```

### Step 3: 更新模板配置

在 templates/.../config.json 中，替换 `/api/flux-kontext-edit`：

```json
{
  "pipeline": {
    "steps": [
      {
        "id": "subject_1_step_2",
        "api": "/api/flux-2-pro-edit",  // 新 API，自动选择模型
        "name": "智能编辑 (Flux)",
        "params": {
          "prompt": "..."
        }
      }
    ]
  }
}
```

### Step 4: 测试验证

```bash
# 测试 1: 简单编辑
python edit.py --input test.png --prompt "change background" --model flux-2-pro

# 测试 2: 验证参数映射
python -c "from lib.api.models_config import build_model_input; print(build_model_input('flux-2-pro', image='data:image/png;base64,xxx', prompt='test'))"

# 预期输出: {"input_images": ["data:image/png;base64,xxx"], "prompt": "test", ...}
```

## 关键决策点

### Q: 应该默认用 flux-2-pro 还是其他模型？
**A**: 用 **flux-2-pro**
- 能力最强，支持 8 图参考和文字
- 成本只高 40%（$0.045 vs $0.025）
- 质量提升明显

### Q: 其他 Flux 模型什么时候用？
**A**: 
- **flux-dev**: 快速测试、成本预算紧张时
- **flux-1.1-pro**: 不需要文字、不需要多图时
- **flux-schnell**: 仅用于快速预览（成本最低）

### Q: 如何处理多图参考？
**A**: flux-2-pro 原生支持最多 8 张参考图
- 参数名: `input_images`（数组格式）
- 自动索引：prompt 中可以用 `image 1`, `image 2` 等指代

## 修复检查清单

- [ ] 更新 models_config.py 中所有 Flux 模型的参数映射
- [ ] 在 orchestrate.py 中实现 `_select_flux_model()` 方法
- [ ] 替换硬编码的 `--model flux-2-pro` 为智能选择
- [ ] 更新模板配置中的 `/api/flux-kontext-edit` → `/api/flux-2-pro-edit`
- [ ] 添加单元测试：验证 build_model_input 正确映射参数
- [ ] 测试端到端：从 edit.py 调用到 Replicate API
- [ ] 文档更新：说明 Agent 如何选择 Flux 模型

## 官方文档参考

- **Flux-2-Pro**: https://replicate.com/black-forest-labs/flux-2-pro
- **Replicate API 文档**: https://replicate.com/docs/api/rest

## 成本估算

| 场景 | 模型 | 成本 | 适用情况 |
|------|------|------|---------|
| 标准编辑 | flux-2-pro | $0.045 | 需要最高质量 |
| 低成本编辑 | flux-dev | $0.025 | 成本敏感 |
| 快速预览 | flux-schnell | $0.003 | 开发测试 |

**建议**：默认用 flux-2-pro，除非有特殊需求。
