# 模板导入检查清单

导入前/后参考此清单，确保导出模板符合项目规范。

## 导入前检查

- [ ] 源目录包含 `config.json`
- [ ] `layers.background.path` 指向的文件存在
- [ ] `layers.frame.path`（如使用）指向的文件存在
- [ ] `variants/` 下存在对应变体 JSON（如 single.json）

## 导入后验证

运行 template-loader 验证：

```bash
python .cursor/skills/template-loader/scripts/loader.py --action validate --template <template_id>
```

## 常见问题

### 1. config.id 与目录名不一致

导入脚本会自动将 `config.id` 修正为模板目录名（`template_id`），保证项目内一致性。

### 2. 资源路径缺失

若 `layers` 中引用的文件在源目录中不存在，导入会标记为 `partial`，需手动补全或修正 config。

### 3. 批量导入时 --id 无效

`--id` 仅对单模板 `--source` 生效。批量导入时，每个子目录的 `template_id` 自动生成（目录名或拼音 slug）。

### 4. 中文目录名

中文目录名会**自动转为拼音 slug**（如 `零食圈圈` → `lingshi_quanquan`），避免路径乱码。`config.name` 保留原中文，用于显示和匹配。
