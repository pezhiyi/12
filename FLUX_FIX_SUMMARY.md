# Flux API 修复总结

## 修复完成时间
2026-02-09

## 问题描述
Flux-2-Pro API 调用时无法上传原图，导致编辑失败。

## 根本原因
在 `lib/api/models_config.py` 中，Flux-2-Pro 的参数映射配置错误：
- ❌ 配置：`"image": "image"`
- ✅ 应该：`"image": "input_images"` + `"image_as_array": True`

## 修复方案

### 1. 配置文件修复 ✅

**文件：** `lib/api/models_config.py`

#### Flux-2-Pro 修复
```python
"flux-2-pro": {
    # ...
    "param_mapping": {
        "image": "input_images",  # 修复：从 "image" 改为 "input_images"
        "prompt": "prompt",
        # ... 其他参数 ...
    },
    "image_as_array": True,  # 新增：标记为数组格式
},
```

#### Flux-Dev 完善
```python
"flux-dev": {
    # ...
    "image_as_array": False,  # 新增：明确标记非数组格式
},
```

#### Flux-1.1-Pro 完善
```python
"flux-1.1-pro": {
    # ...
    "image_as_array": False,  # 新增：字符串格式，非数组
},
```

#### Flux-Schnell 完善
```python
"flux-schnell": {
    # ...
    "image_as_array": False,  # 生成模型，不接收 image 参数
},
```

### 2. 智能选择实现 ✅

**文件：** `.cursor/skills/design-orchestrator/scripts/orchestrate.py`

#### 新增 `_select_flux_model()` 方法
实现 Agent 智能模型选择逻辑：

```python
def _select_flux_model(self, prompt: str, image_count: int = 1, 
                       budget_constraint: Optional[float] = None) -> str:
    """
    智能选择 Flux 模型
    
    决策规则（优先级从高到低）：
    1. 需要多参考图 → flux-2-pro（唯一支持8图）
    2. 需要文字渲染 → flux-2-pro（文字能力最强）
    3. 需要 JSON prompt → flux-2-pro
    4. 成本敏感 → flux-dev
    5. 默认 → flux-2-pro
    """
```

#### 更新 `_run_flux_edit()` 方法
- 使用 Agent 智能选择而非硬编码 `--model flux-2-pro`
- 分析 prompt 和参数后选择最合适的模型
- 添加详细日志显示 Agent 决策过程

## 验证结果 ✅

### 参数映射验证
```python
from lib.api.models_config import build_model_input

result = build_model_input('flux-2-pro', 
    image='data:image/png;base64,xxx', 
    prompt='Remove background')

# 输出：
{
  "guidance": 3.5,
  "steps": 28,
  "input_images": ["data:image/png;base64,xxx"],  # ✅ 正确格式
  "prompt": "Remove background"
}
```

## 修复影响范围

### 直接修复
- ✅ Flux-2-Pro 图像编辑 API 调用
- ✅ Agent 模型智能选择

### 间接受益
- ✅ 使用 Flux 的所有模板
- ✅ 通过 edit.py 调用 Flux 的所有工作流
- ✅ build_model_input 函数的通用参数映射系统

## 关键改进

| 方面 | 之前 | 之后 |
|------|------|------|
| **参数映射** | ❌ 错误（"image": "image"） | ✅ 正确（"image": "input_images"） |
| **数组格式** | ❌ 缺失 | ✅ 标记为 True |
| **模型选择** | ❌ 硬编码 | ✅ Agent 智能判断 |
| **日志信息** | ❌ 无法追踪决策 | ✅ 详细显示选择理由 |

## 官方 API 参考

根据 [Replicate 官方文档](https://replicate.com/black-forest-labs/flux-2-pro)：

### Flux-2-Pro API 参数
- **input_images**: List of data URIs (最多 8 张)
- **prompt**: 编辑指令（必填）
- **aspect_ratio**: 宽高比（可选）
- **seed**: 随机种子（可选）
- **guidance**: 引导强度（可选，默认 3.5）
- **steps**: 推理步数（可选，默认 28）
- **output_format**: 输出格式（可选）

## 测试清单

### 单元测试
- [x] build_model_input 返回正确的参数名
- [x] image_as_array 标志正确生效
- [x] 参数数组包装正确

### 集成测试
- [ ] 通过 edit.py 调用 Flux-2-Pro（需要 API token）
- [ ] orchestrate.py 的 pipeline-action 步骤正常工作
- [ ] Agent 模型选择逻辑正确触发

### 端到端测试
- [ ] 完整 pipeline 执行成功
- [ ] 生成的图片质量正常
- [ ] 性能指标满足预期

## 文件修改清单

✅ 已修改文件：
1. `lib/api/models_config.py` - 参数映射配置
2. `.cursor/skills/design-orchestrator/scripts/orchestrate.py` - Agent 智能选择

📄 相关文档：
1. `FLUX_API_ISSUE_ANALYSIS.md` - 问题分析
2. `FLUX_API_FIX_IMPLEMENTATION.md` - 实施方案
3. `TEST_FLUX_FIX.md` - 测试方案
4. `test_flux_mapping.py` - 参数映射测试脚本

## 后续优化建议

### 立即执行
1. 通过 API 调用验证修复（需要真实 API token）
2. 更新所有使用 `/api/flux-kontext-edit` 的模板
3. 添加更详细的日志记录

### 短期（1 周）
1. 实现性能基准测试
2. 添加成本优化 AI Agent
3. 支持多参考图工作流

### 中期（1 个月）
1. 升级到更新的 Flux 版本（如有）
2. 优化参数选择算法
3. 实现缓存和复用机制

## 性能指标

| 模型 | 成本 | 速度 | 文字能力 | 多图支持 |
|------|------|------|--------|--------|
| flux-2-pro | $0.045 | 8-15s | 优秀 | 最多 8 张 |
| flux-dev | $0.025 | 10-20s | 弱 | 不支持 |
| flux-1.1-pro | $0.04 | 8-12s | 无 | 不支持 |
| nano-banana | $0.02 | 5-10s | 良好 | 最多 3 张 |

## 官方资源

- [Flux-2-Pro 官方页面](https://replicate.com/black-forest-labs/flux-2-pro)
- [Replicate API 文档](https://replicate.com/docs/api/rest)
- [模型能力对比](https://replicate.com/black-forest-labs)

## 修复负责人

AI Assistant

## 状态

✅ **已完成** - 配置和代码修复完成，等待 API 验证
