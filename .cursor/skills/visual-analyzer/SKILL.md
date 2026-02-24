---
name: visual-analyzer
description: |
  图片编辑视觉分析辅助 Skill（Isaac 0.1 VLM）。
  定位：辅助工具，提供数据和建议，Agent 做最终决策。
  前置分析：头部位置、边界清晰度、背景复杂度、抠图难度评估。
  最终检测：验收结果，返回通过/不通过清单。
  是否调用由 Agent 判断，不强制。
compatibility: Python 3.9+, replicate
metadata:
  layer: capability
  version: "1.1"
---

# Visual Analyzer（辅助工具）

> **定位**：为 Agent 提供图片分析信息，辅助 Agent 做决策。
> 工具提供数据 → Agent 判断 → Agent 决策。

## 核心理念

```
                    visual-analyzer
                          │
                          ▼
             ┌─────────────────────────┐
             │ 图片分析结果（数据）    │
             │ - 头部位置              │
             │ - 边界清晰度            │
             │ - 背景复杂度            │
             │ - 抠图难度评估          │
             │ - 模型建议（参考）      │
             └─────────────────────────┘
                          │
                          ▼
             ┌─────────────────────────┐
             │ Agent（决策者）         │
             │ - 查看分析结果          │
             │ - 综合判断              │
             │ - 决定用什么模型        │
             │ - 决定 prompt 怎么写    │
             │ - 执行并检查结果        │
             └─────────────────────────┘
```

## 何时使用

### 触发条件（Agent 判断）

**情况 1：预判图片可能比较难**
- 图片背景复杂、杂乱
- 主体和背景颜色接近
- 毛发/边缘看起来难处理
- 不确定用什么模型/参数

**情况 2：结果和预期差别太大**
- 抠图结果有明显问题（残留、缺失）
- 边缘质量差
- 需要分析原因，决定如何调整

### 不需要调用的情况

- 图片简单清晰，背景干净
- Agent 有信心直接处理
- 快速测试/预览

### 使用方式

```
Agent 看到图片
    │
    ├─ 简单 → 直接处理，不调用
    │
    └─ 可能难 / 不确定 → 调用 visual-analyzer
                              │
                              ▼
                        获取分析信息
                              │
                              ▼
                        Agent 参考后决策
```

```
Agent 看到结果
    │
    ├─ 符合预期 → 继续下一步
    │
    └─ 差别太大 → 调用 visual-analyzer 分析原因
                              │
                              ▼
                        了解问题在哪
                              │
                              ▼
                        Agent 决定如何调整
```

## 命令

### 前置分析

```bash
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --image <图片路径> \
  [--session-id <id>] \
  [--use-cache]
```

有 `--session-id` 且 `--use-cache` 时，若存在 `data/sessions/<id>/process/visual_analysis.json` 且图像未换，则直接返回缓存。

### 最终检测

```bash
# 中文 checklist 使用 Base64 编码传递（解决 PowerShell 编码问题）
# 示例: "主体完整,抠图干净" -> 5Li75L2T5a6M5pW0LOaKoOWbvuW5suWHgA==
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --mode final_check \
  --image <最终图路径> \
  [--session-id <id>] \
  [--checklist-b64 <Base64编码的checklist>]
```

带 `--session-id` 时会尝试加载模板 quality_checklist 与 state/user_text 合并为检测清单。

### 输出

- 前置分析：JSON，含 position、area_ratio、subject_type、raw 等
- 最终检测：JSON，含 pass、items、suggestions、raw

## 输出示例（前置分析）

```json
{
  "status": "success",
  "analysis": {
    "head": {
      "location": "center-upper",
      "size_percent": 35,
      "clarity": "clear",
      "boundary_with_body": "fuzzy"
    },
    "background": {
      "complexity": "complex",
      "contrast_with_subject": "medium"
    },
    "extraction_assessment": {
      "difficulty": "hard",
      "reasons": ["头身边界不清晰", "背景复杂"],
      "model_suggestion": "nano-banana-pro",
      "prompt_hints": ["强调边界处理", "使用语义分割"]
    }
  }
}
```

## Agent 如何使用分析结果

### 预判难度时

| 分析结果 | Agent 判断 | Agent 决策 |
|---------|-----------|-----------|
| difficulty: easy | 任务简单 | 用标准模型，标准 prompt |
| difficulty: hard | 任务复杂 | 考虑用更好的模型，定制 prompt |
| boundary: fuzzy | 边界难处理 | prompt 中加边界处理指令 |
| background: complex | 背景复杂 | prompt 中强调语义分割 |

### 结果差别太大时

| 分析发现 | 问题原因 | Agent 调整方向 |
|---------|---------|---------------|
| 边缘有残留 | 背景分离不彻底 | 换更强模型 / 调整 prompt |
| 头部被裁切 | 边界识别错误 | 调整 prompt 明确边界位置 |
| 形状变形 | 模型过度处理 | 换模型 / 简化 prompt |
| 毛发丢失 | 边缘处理过度 | prompt 强调保留毛发 |

**重点：分析结果是参考，最终决策由 Agent 做**

## 参考

- [lib/api/image_understanding/README.md](../../../lib/api/image_understanding/README.md) - API 说明
- [Replicate Isaac 0.1](https://replicate.com/perceptron-ai-inc/isaac-0.1)
