# 图像理解 API（Isaac 0.1）

用于在图片编辑流程中做**前置分析**和**最终检测**，由 Agent 按需调用。

## 官方文档

- [Replicate: perceptron-ai-inc/isaac-0.1](https://replicate.com/perceptron-ai-inc/isaac-0.1)

## API 参数（与 Replicate 一致）

| 参数 | 类型 | 说明 |
|------|------|------|
| image | string | 图片 URL 或 data URI（本地图转 data URI） |
| prompt | string | 问题或指令 |
| response | string | 可选。需坐标/框时用 `"box"`，否则文本 `"text"` |
| max_new_tokens | int | 可选，默认 256 |

## 使用方式

```python
from lib.api.image_understanding import IsaacClient

client = IsaacClient()

# 通用问答
text = client.analyze("path/to/image.png", "Where is the head? Give center as x%, y%.")

# 前置分析（位置、面积、类型等，一次拿全）
info = client.get_subject_info("path/to/image.png")

# 最终检测（质量清单）
result = client.final_check("path/to/final.png", checklist=["主体完整", "抠图干净"])
# result["pass"], result["items"], result["suggestions"]
```

## 与 visual-analyzer Skill

- 命令行入口：`.cursor/skills/visual-analyzer/scripts/analyze.py`
- 是否调用、调用几次由 Agent 根据顶层规则判断，见 `.cursor/rules/agent-skill-mode.mdc`。
