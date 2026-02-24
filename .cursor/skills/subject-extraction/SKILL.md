---
name: subject-extraction
description: |
  从图片中抠出主体，移除背景，输出透明 PNG。
  Use when user uploads images and needs transparent PNG output for composition.
compatibility: Python 3.9+, Replicate API
metadata:
  layer: capability
  version: "2.1"
  author: auto-design
---

# Subject Extraction

从图片中抠出主体，移除背景，输出透明 PNG。

## 能力

- 移除图片背景，保留主体
- 输出透明 PNG 格式
- 支持多种抠图模型（BiRefNet、BackgroundRemover851）
- 自动质量校验
- 智能跳过已透明图片

## 调用方式

### 单文件抠图

```bash
python .cursor/skills/subject-extraction/scripts/extract.py \
  --input D:\path\to\input.png \
  --output-dir D:\path\to\output\
```

### 批量抠图

```bash
python .cursor/skills/subject-extraction/scripts/extract.py \
  --input D:\path\to\img_a.png D:\path\to\img_b.png \
  --output-dir D:\path\to\output\
```

### 指定输出路径

```bash
python .cursor/skills/subject-extraction/scripts/extract.py \
  --input D:\path\to\input.png \
  --output D:\path\to\output\custom_name.png
```

### 指定模型

```bash
python .cursor/skills/subject-extraction/scripts/extract.py \
  --input D:\path\to\input.png \
  --output-dir D:\path\to\output\ \
  --model birefnet
```

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --input | str | 是 | 输入图片路径（支持多个） |
| --output | str | 否 | 输出路径（单文件时使用） |
| --output-dir | str | 否 | 输出目录（批量时使用） |
| --model | str | 否 | 抠图模型，默认 "birefnet" |

## 可用模型

| 模型 | 费用 | 特点 | 适用场景 |
|-----|------|------|----------|
| birefnet | $0.0014 | 专业级边缘处理 | 毛发、透明物体、复杂边缘 |
| background-remover-851 | $0.00047 | 标准、快速 | 简单背景、批量处理 |

## 返回值

```json
{
  "status": "success",
  "output": "D:\\path\\to\\output\\extract_001.png",
  "model": "birefnet",
  "cost_usd": 0.0014
}
```

## 质量校验

抠图后自动进行质量校验：

| 检查项 | 有效范围 | 失败处理 |
|-------|---------|---------|
| Alpha 覆盖率 | 5% ~ 60% | 重试或降级 |
| 最大连通域占比 | >= 80% | 警告 |
| 长宽比 | 0.6 ~ 1.8 | 警告 |

## 智能跳过

如果检测到输入已是透明底图（alpha 覆盖率 < 50%），自动跳过抠图步骤。

## 注意事项

- 需要设置环境变量：`REPLICATE_API_TOKEN`
- 支持的输入格式：PNG, JPG, WEBP
- 输出始终为 PNG 格式（支持透明通道）
- 输出命名遵循 NAMING_SPEC v2.0：`extract_{NNN}.png`
