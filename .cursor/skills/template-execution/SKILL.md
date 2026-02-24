---
name: template-execution
description: |
  模板执行唯一入口。load from registry -> select variant -> validate -> normalize -> render -> export。
  其他模块不得直接调用 compose。Use when executing template composition, running template workflow.
compatibility: Python 3.9+
metadata:
  layer: foundation
  engine: engine/template_executor
---

# TemplateExecutionSkill

唯一运行入口，所有模板合成必须经此执行。

## 流程

```
load template from registry
→ select variant
→ validate template
→ normalize resources
→ render layers
→ export output
```

## 禁止行为

- ❌ 其他模块不得直接调用 compose
- ❌ 不得跳过 registry 加载
- ❌ 不得跳过 Schema 校验

## 调用

```python
from engine.template_executor import run_execution

result = run_execution(
    template_id="snack_circle",
    variant_id="single",
    output_path=Path("output.png"),
)
```
