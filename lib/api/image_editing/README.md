# 图片编辑 API 选择指南

Agent 在执行图片编辑任务前，请先阅读本文档选择合适的 API。

## 可用 API

| API | 文件 | 费用/次 | 速度 | 中文支持 | 分辨率 | 适用场景 |
|-----|------|---------|------|----------|--------|----------|
| **Flux 2 Pro** | `flux_2_pro.py` | $0.05 | 5-15s | 差 | 1MP | 高质量编辑、风格转换 |
| **Nano Banana Pro** | `nano_banana_pro.py` | $0.08 | 6-12s | 好 | 4K | 中文文字、高分辨率 |
| **Nano Banana** | `nano_banana.py` | $0.025 | 4-8s | 好 | 2K | 中文文字、预算优先 |
| **Flux Dev** | `flux_dev.py` | $0.025 | 8s | 差 | 1MP | 通用编辑、基础需求 |

## 选择决策树

```
开始
│
├─ 需要中文文字？
│   ├─ 是 → 需要 4K 分辨率？
│   │        ├─ 是 → Nano Banana Pro ($0.08)
│   │        └─ 否 → Nano Banana ($0.025)
│   │
│   └─ 否 → 需要高质量编辑？
│            ├─ 是 → Flux 2 Pro ($0.05)
│            └─ 否 → Flux Dev ($0.025)
```

## 选择逻辑（供 Agent 使用）

```python
def choose_image_editing_api(
    need_chinese_text: bool = False,
    need_4k: bool = False,
    need_high_quality: bool = False,
    budget_priority: bool = False,
) -> str:
    """
    返回推荐的 API 文件名
    
    Args:
        need_chinese_text: 是否需要渲染中文
        need_4k: 是否需要 4K 分辨率
        need_high_quality: 是否需要高质量编辑
        budget_priority: 是否优先考虑预算
        
    Returns:
        API 文件名 (不含 .py)
    """
    if need_chinese_text:
        if need_4k:
            return "nano_banana_pro"
        else:
            return "nano_banana"
    
    if need_high_quality and not budget_priority:
        return "flux_2_pro"
    
    return "flux_dev"
```

## API 详情

### Flux 2 Pro

- **官方文档**: https://replicate.com/black-forest-labs/flux-2-pro
- **模型 ID**: `black-forest-labs/flux-2-pro`
- **费用**: $0.05/次
- **特点**:
  - 高质量图像编辑
  - 优秀的风格转换能力
  - 不支持中文文字渲染
- **输入参数**:
  - `prompt`: 编辑描述 (必填)
  - `input_images`: 输入图片数组 (必填，数组格式)
  - `aspect_ratio`: 宽高比
  - `output_format`: 输出格式
  - `output_quality`: 输出质量

### Nano Banana Pro

- **官方文档**: https://replicate.com/google/nano-banana-pro
- **模型 ID**: `google/nano-banana-pro`
- **费用**: $0.08/次
- **特点**:
  - 支持 4K 分辨率
  - 优秀的中文文字渲染
  - Google 最新模型
- **输入参数**:
  - `prompt`: 编辑描述 (必填)
  - `image_input`: 输入图片数组 (必填，数组格式)
  - `resolution`: 分辨率 ("1K"/"2K"/"4K")

### Nano Banana

- **官方文档**: https://replicate.com/google/nano-banana
- **模型 ID**: `google/nano-banana`
- **费用**: $0.025/次
- **特点**:
  - 性价比最高
  - 支持中文文字
  - 最大 2K 分辨率
- **输入参数**:
  - `prompt`: 编辑描述 (必填)
  - `image_input`: 输入图片数组 (必填，数组格式)
  - `resolution`: 分辨率 ("1K"/"2K")

### Flux Dev

- **官方文档**: https://replicate.com/black-forest-labs/flux-dev
- **模型 ID**: `black-forest-labs/flux-dev`
- **费用**: $0.025/次
- **特点**:
  - 通用编辑能力
  - 费用低
  - 适合基础编辑需求
- **输入参数**:
  - `prompt`: 编辑描述 (必填)
  - `image`: 输入图片 (必填，字符串 URI)
  - `prompt_strength`: 编辑强度

## 使用示例

```python
# Agent 先读取此 README，然后根据任务选择 API

# 示例 1: 需要添加中文文字
from lib.api.image_editing.nano_banana import NanoBanana

editor = NanoBanana()
result = editor.edit(
    image_path="input.png",
    output_path="output.png",
    prompt="添加中文文字'可爱的猫咪'",
)

# 示例 2: 高质量风格编辑
from lib.api.image_editing.flux_2_pro import Flux2Pro

editor = Flux2Pro()
result = editor.edit(
    image_path="input.png",
    output_path="output.png",
    prompt="convert to watercolor painting style",
)
```

## 费用对比

| 场景 | Flux 2 Pro | Nano Banana Pro | Nano Banana | Flux Dev |
|------|------------|-----------------|-------------|----------|
| 单张编辑 | $0.05 | $0.08 | $0.025 | $0.025 |
| 10 张 | $0.50 | $0.80 | $0.25 | $0.25 |
| 100 张 | $5.00 | $8.00 | $2.50 | $2.50 |
