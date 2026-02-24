---
name: template-loader
description: |
  加载和验证模板配置，支持变体自动选择。
  Use when initializing a design task, switching templates, or understanding template capabilities.
compatibility: Python 3.9+
metadata:
  layer: foundation
  version: "2.1"
  author: auto-design
---

# Template Loader

加载和验证模板配置，支持变体自动选择。

## 能力

- 加载模板基础配置
- 根据主体数量自动选择变体
- 合并基础配置和变体配置
- 验证模板配置完整性
- 列出所有可用模板

## 调用方式

### 获取变体配置（推荐）

根据主体数量自动选择对应变体，返回合并后的完整配置。

```bash
python .cursor/skills/template-loader/scripts/loader.py \
  --action variant \
  --template fresh_blue_pink \
  --subject-count 2
```

### 获取模板摘要

```bash
python .cursor/skills/template-loader/scripts/loader.py \
  --action summary \
  --template fresh_blue_pink
```

### 加载基础配置

```bash
python .cursor/skills/template-loader/scripts/loader.py \
  --action load \
  --template fresh_blue_pink
```

### 列出所有模板

```bash
python .cursor/skills/template-loader/scripts/loader.py \
  --action list
```

### 验证模板

```bash
python .cursor/skills/template-loader/scripts/loader.py \
  --action validate \
  --template fresh_blue_pink
```

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --action | str | 是 | 操作类型：variant/summary/load/list/validate |
| --template | str | 部分 | 模板 ID（list 不需要） |
| --subject-count | int | 否 | 主体数量（variant 时使用） |

## 返回值

### variant 操作

```json
{
  "status": "success",
  "template_meta": {
    "category": "pet_customization",
    "design_style": "清新可爱"
  },
  "variant_summary": {
    "id": "double",
    "subject_count": 2
  },
  "key_params": {
    "subjects": [
      {"scale": 0.45, "anchor": [0.35, 0.5]},
      {"scale": 0.45, "anchor": [0.65, 0.5]}
    ]
  },
  "quality_checklist": ["主体完整", "边缘清晰"],
  "reference_image": "D:\\...\\references\\double_example.png",
  "merged_config": { ... }
}
```

### summary 操作

```json
{
  "status": "success",
  "agent_summary": { ... },
  "variants": ["single", "double", "triple"],
  "reference_images": ["single_example.png", "double_example.png"]
}
```

### list 操作

```json
{
  "status": "success",
  "templates": [
    {"id": "fresh_blue_pink", "name": "清新粉蓝"},
    {"id": "template02", "name": "模板02"}
  ]
}
```

## 模板结构

```
templates/{template_id}/
├── config.json           # 基础配置
├── variants/             # 变体配置
│   ├── single.json       # 单主体
│   ├── double.json       # 双主体
│   └── triple.json       # 三主体
├── backgrounds/          # 背景图
├── elements/             # 装饰元素
└── references/           # 参考图
    ├── single_example.png
    ├── double_example.png
    └── triple_example.png
```

## 配置优先级

```
变体配置 > 基础配置 > 默认值
```

## 注意事项

- 模板目录位于 `templates/` 下
- 变体配置会覆盖基础配置中的同名字段
- 参考图用于理解目标效果
