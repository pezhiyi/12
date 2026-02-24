---
name: template-registry
description: |
  管理 template_registry.json。Loader 仅从此加载，不扫描目录。
  Use when listing templates, registering new templates, or querying template metadata.
compatibility: Python 3.9+
metadata:
  layer: foundation
  engine: engine/registry_manager
---

# TemplateRegistrySkill

所有模板必须从 registry 加载。Registry 结构：

```json
{
  "template_id": {
    "path": "...",
    "version": "2.0",
    "engine_version": "3.0",
    "status": "active",
    "normalized": true
  }
}
```

## 调用

```python
from engine.registry_manager import get_registry, get_template_entry, register_template
```
