---
name: image-enhancement
description: |
  Enhance image quality using AI upscaling and processing.
  Use when final output needs higher resolution or quality improvement.
compatibility: Python 3.9+, Replicate API
metadata:
  layer: capability
  version: "1.0"
  author: auto-design
---

# Image Enhancement

使用 AI 增强图片质量，支持超分辨率和画质优化。

## 使用场景

- 最终输出需要更高分辨率
- 图片有噪点或模糊需要修复
- 需要放大低分辨率素材

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| input | str | 是 | 输入图片路径 |
| output | str | 否 | 输出路径 |
| scale | int | 否 | 放大倍数，默认 2 |
| model | str | 否 | 增强模型 |

## 执行

```bash
python .cursor/skills/image-enhancement/scripts/enhance.py \
  --input final.png \
  --output final_hd.png \
  --scale 2
```

## 支持的模型

| 模型 | 特点 | 适用场景 |
|-----|------|---------|
| real-esrgan | 通用超分 | 大多数图片 |
| gfpgan | 人脸修复 | 包含人脸的图片 |
| swinir | 细节增强 | 纹理丰富的图片 |

## Notes

- 增强操作计算量较大，建议仅在最终输出时使用
- 2x 放大一般足够，4x 会显著增加处理时间
- 需要设置环境变量：`REPLICATE_API_TOKEN`
