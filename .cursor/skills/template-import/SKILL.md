---
name: template-import
description: |
  将导出模板转化为项目可用模板，执行 Schema 校验、版本迁移、ResourceNormalization、生成 manifest、更新 registry。
  Use when importing exported templates, converting design exports to project templates, or batch importing.
compatibility: Python 3.9+
metadata:
  layer: foundation
  version: "3.0"
  engine: engine/template_import_orchestrator
---

# TemplateImportSkill

Universal Template Engine 模板导入技能。所有模板必须经此流程导入，禁止直接 copy 后使用。

## 流程

```
User Import → Schema Validate → Version Check → Auto Migration
→ ResourceNormalizationSkill → Generate manifest.json → Update template_registry.json
```

## 禁止行为

- ❌ 不允许直接 copy 后使用
- ❌ 不允许跳过 Schema 校验
- ❌ 不允许假设存在 layers.decorations（须统一为 layers[]）

## 调用方式

### 单模板导入

```bash
python .cursor/skills/template-import/scripts/import.py --source "D:\模板导出文件\零食圈圈"
```

### 指定 ID

```bash
python .cursor/skills/template-import/scripts/import.py --source "D:\模板导出文件\零食圈圈" --id snack_circle
```

### 批量导入

```bash
python .cursor/skills/template-import/scripts/import.py --source-dir "D:\模板导出文件"
```

## 与 engine 关系

逻辑集中在 `engine/template_import_orchestrator.py`，import.py 仅调用 `run_import()`。
