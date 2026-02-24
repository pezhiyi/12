---
name: template-validation
description: |
  校验模板 config 是否符合 template_schema.json。所有 layer 必须包含 type、path、anchor、scale、max_canvas_ratio。
  Use when validating template config, checking layer structure, or before template import/render.
compatibility: Python 3.9+
metadata:
  layer: foundation
  engine: engine/template_validator
---

# TemplateValidationSkill

基于 Schema 的模板校验，无字段硬编码。

## 校验规则

- 必须存在：id、name、canvas、layers
- 所有 layer 必须包含：type、path、anchor、scale、max_canvas_ratio
- anchor 必须在 0~1
- scale 必须 > 0
- max_canvas_ratio ≤ 1.5
- 禁止默认值（由 Schema 约束）

## 调用

```python
from engine.template_validator import validate_with_schema

valid, errors = validate_with_schema(config, schema)
```
