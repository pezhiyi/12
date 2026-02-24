---
name: image-generator
description: |
  使用 Replicate API 编辑和生成图像。
  主要用于编辑现有图片（背景替换、文字添加、风格调整等）。
  也可用于智能抠图：指定抠头部、抠脸部、抠特定部位（AI 理解语义）。
  触发词：编辑图片、改图、换背景、加文字、生成图片、做海报、抠头部、抠脸、智能抠图。
compatibility: Python 3.9+, replicate
metadata:
  layer: capability
  version: "2.4"
  author: auto-design
---

# Image Generator / Editor

使用 Replicate API 编辑和生成图像。

## 能力

- 图片编辑（换背景、调色、风格转换）
- 智能抠图（抠头部、脸部、特定部位）
- 文字渲染（部分模型支持）
- 图片生成（文生图）
- 预算控制

## 调用方式

### 图片编辑（主入口）

```bash
python .cursor/skills/image-generator/scripts/edit.py \
  --input D:\path\to\input.png \
  --prompt-b64 <Base64编码的prompt> \
  --model nano-banana \
  --out-dir D:\path\to\output\
```

### 图片生成

```bash
python .cursor/skills/image-generator/scripts/generate.py \
  --prompt-b64 <Base64编码的prompt> \
  --model nano-banana \
  --out-dir D:\path\to\output\
```

### 设置预算限制

```bash
python .cursor/skills/image-generator/scripts/edit.py \
  --input D:\path\to\input.png \
  --prompt-b64 <Base64编码> \
  --budget 0.05
```

## 参数

### edit.py

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --input | str | 是 | 输入图片路径 |
| --prompt-b64 | str | 是 | Base64 编码的 prompt（中文必须用此参数） |
| --model | str | 否 | 模型名称，默认 nano-banana |
| --budget | float | 否 | 预算限制（USD） |
| --size | str | 否 | 输出尺寸：1K/2K/4K（仅 Pro 模型） |
| --aspect-ratio | str | 否 | 宽高比 |
| --seed | int | 否 | 随机种子 |
| --out-dir | str | 否 | 输出目录 |

### generate.py

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --prompt-b64 | str | 是 | Base64 编码的 prompt |
| --model | str | 否 | 模型名称 |
| --budget | float | 否 | 预算限制（USD） |
| --aspect-ratio | str | 否 | 宽高比 |
| --size | str | 否 | 输出尺寸（仅 Pro 模型） |
| --out-dir | str | 否 | 输出目录 |

## 可用模型

| 模型 | 费用 | 文字支持 | 最大分辨率 | 适用场景 |
|------|------|---------|-----------|----------|
| flux-schnell | $0.003 | 否 | 1MP | 快速预览、测试 |
| nano-banana | $0.02 | 是 | 2K | 日常编辑、智能抠图 |
| flux-1.1-pro | $0.04 | 否 | 1MP | 艺术创作（无文字） |
| flux-2-pro | $0.045 | 是 | 2K | 角色一致性、精确文字 |
| nano-banana-pro | $0.08 | 是 | 4K | 专业设计、高分辨率 |

## 返回值

```json
{
  "status": "success",
  "output": "D:\\path\\to\\output\\edit_xxx.png",
  "cost": {
    "model": "nano-banana",
    "estimated_usd": 0.02,
    "budget_usd": 0.05,
    "within_budget": true
  }
}
```

### 预算超限返回

```json
{
  "status": "budget_warning",
  "error": "Model nano-banana-pro costs $0.08, exceeds budget $0.05",
  "suggestion": {
    "model": "nano-banana",
    "cost_usd": 0.02
  }
}
```

## 常用 Prompt 示例

### 智能抠头部

```
Remove everything except the pet's head. Keep only the head, no neck, no body.
```

### 换背景

```
Change background to white
```

### 风格转换

```
Convert to watercolor painting style
```

## 注意事项

- 需要设置环境变量：`REPLICATE_API_TOKEN`
- 中文 prompt 必须使用 `--prompt-b64` 参数（Base64 编码）
- 只有 nano-banana 系列支持文字渲染
- 只有 nano-banana-pro 支持 4K 输出

### ⚠️ 无法输出透明背景（重要）

编辑 API（nano-banana、nano-banana-pro 等）**无法输出透明背景**！

**Prompt 中禁止写：**
- ❌ "transparent background"
- ❌ "remove background"  
- ❌ "on transparent"
- ❌ "PNG with transparency"

这些提示词不会生效，反而可能导致结果异常。

**如需透明背景：**
```
编辑 API 输出 → subject-extraction（birefnet）抠图 → 透明 PNG
```
