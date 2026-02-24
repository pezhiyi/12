---
name: resource-normalization
description: |
  对模板所有 layer 资源执行尺寸归一化。max_allowed_size = canvas_max * max_canvas_ratio。
  Use when ensuring template resources fit within canvas bounds, or before template execution.
compatibility: Python 3.9+
metadata:
  layer: foundation
  engine: engine/resource_normalizer
---

# ResourceNormalizationSkill

防止任何 Layer 资源尺寸失控。统一 Layer 逻辑，禁止 `if layer.type == "frame"` 等特殊分支。

## 规则

```
max_allowed_size = canvas_max * max_canvas_ratio
if resource_size > max_allowed_size:
    auto_resize()
```

适用于：background、subject、frame、decoration、effect。

## 调用

```python
from engine.resource_normalizer import normalize_layer_resources

result = normalize_layer_resources(config, template_dir, write_back=True)
```
