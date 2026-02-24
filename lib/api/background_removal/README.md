# 背景移除 API 选择指南

Agent 在执行抠图任务前，请先阅读本文档选择合适的 API。

## 可用 API

| API | 文件 | 费用/次 | 速度 | 质量 | 适用场景 |
|-----|------|---------|------|------|----------|
| **BiRefNet** | `birefnet.py` | $0.0014 | 1-7s | 专业级 | 毛发、透明物体、复杂边缘 |
| **851-labs** | `background_remover_851.py` | $0.00047 | ~3s | 标准 | 简单背景、批量处理 |

## 选择决策树

```
开始
│
├─ 需要处理毛发/透明物体/复杂边缘？
│   ├─ 是 → BiRefNet ($0.0014)
│   └─ 否 → 批量处理或预算优先？
│            ├─ 是 → 851-labs ($0.00047)
│            └─ 否 → BiRefNet ($0.0014)
```

## 选择建议

### 高质量场景：BiRefNet

BiRefNet 适用于需要高质量抠图的场景：
- 宠物抠图（毛发边缘处理优秀）
- 人物抠图（头发细节保留）
- 产品抠图（透明/反光物体）
- 复杂背景分离

### 预算优先场景：851-labs

851-labs 适用于简单场景和批量处理：
- 简单背景移除（纯色背景、清晰边界）
- 批量处理（费用仅为 BiRefNet 的 1/3）
- 快速预览（速度快，约 3 秒）

## API 详情

### BiRefNet

- **官方文档**: https://replicate.com/men1scus/birefnet
- **模型 ID**: `men1scus/birefnet`
- **费用**: $0.0014/次（约 714 次/$1）
- **运行环境**: Nvidia A100 (80GB) GPU
- **速度**: 1-7s
- **输入参数**:
  - `image`: 图片 URI（必填）
- **输出**: 透明 PNG

```python
# 使用示例
from lib.api.background_removal.birefnet import BiRefNet

remover = BiRefNet()
result = remover.remove(
    image_path="input.jpg",
    output_path="output.png"
)

if result.success:
    print(f"完成: {result.output_path}")
    print(f"耗时: {result.duration_ms}ms")
    print(f"费用: ${result.cost_usd}")
```

### 851-labs Background Remover

- **官方文档**: https://replicate.com/851-labs/background-remover
- **模型 ID**: `851-labs/background-remover`
- **费用**: $0.00047/次（约 2127 次/$1）
- **运行环境**: Nvidia T4 GPU
- **速度**: ~3s
- **输入参数**:
  - `image`: 图片 URI（必填）
- **输出**: 透明 PNG

```python
# 使用示例
from lib.api.background_removal.background_remover_851 import BackgroundRemover851

remover = BackgroundRemover851()
result = remover.remove(
    image_path="input.jpg",
    output_path="output.png"
)

if result.success:
    print(f"完成: {result.output_path}")
    print(f"耗时: {result.duration_ms}ms")
    print(f"费用: ${result.cost_usd}")
```

## 选择逻辑（供 Agent 参考）

```python
def choose_background_removal_api(
    subject_type: str = "general",  # pet/hair/transparent/simple/general
    quality: str = "high",          # high/standard/preview
    budget_priority: bool = False,  # 是否优先考虑预算
) -> str:
    """
    返回推荐的 API 文件名
    
    Args:
        subject_type: 主体类型
        quality: 质量要求
        budget_priority: 是否预算优先
        
    Returns:
        API 文件名 (不含 .py)
    """
    # 毛发/透明物体/复杂边缘 → BiRefNet
    if subject_type in ["pet", "hair", "transparent"]:
        return "birefnet"
    
    # 预算优先或简单场景 → 851-labs
    if budget_priority or subject_type == "simple":
        return "background_remover_851"
    
    # 默认高质量 → BiRefNet
    return "birefnet"
```

## 费用对比

| 场景 | BiRefNet | 851-labs | 节省 |
|------|----------|----------|------|
| 单张抠图 | $0.0014 | $0.00047 | 66% |
| 批量 100 张 | $0.14 | $0.047 | 66% |
| 批量 1000 张 | $1.40 | $0.47 | 66% |
