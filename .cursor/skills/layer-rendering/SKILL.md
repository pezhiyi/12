---
name: layer-rendering
description: |
  统一图层渲染。按 z_index 顺序渲染所有 Layer，load -> enforce policy -> scale -> anchor -> paste。
  Use when rendering template layers, composing visuals from config, or debugging template output.
compatibility: Python 3.9+
metadata:
  layer: foundation
  engine: engine/layer_renderer
---

# LayerRenderingSkill

所有视觉元素统一为 Layer，无 frame/decoration 特殊逻辑。

## 禁止行为

- ❌ 不允许 `img.resize((size, size))` 强制正方形
- ❌ 不允许跳过 max_canvas_ratio
- ❌ 不允许假设 scale=1

## 流程

```
for layer in layers ordered by z_index:
    load image
    enforce resource policy
    apply scale relative to canvas
    apply anchor
    clamp to safe area
    render
```

## 调用

```python
from engine.layer_renderer import render_layers

canvas = render_layers(config, template_dir, filter_types=["background","frame","decoration","effect"])
```
