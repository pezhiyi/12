---
name: session-manager
description: |
  Manage design sessions: create, load, save state.
  Use when starting new session or managing session lifecycle.
  Note: Version control and rollback are handled by order-history-manager.
compatibility: Python 3.9+
metadata:
  layer: foundation
  version: "2.0"
  author: auto-design
---

# Session Manager

管理设计会话的**生命周期**：创建、加载、保存状态。

> **版本**: 遵循 NAMING_SPEC v2.0  
> **职责边界**：
> - session-manager = 会话生命周期管理（create/load/save/status）
> - order-history-manager = 版本控制（commit/rollback/log）

## 使用场景

- 开始新的设计任务
- 加载已有会话继续编辑
- 查看会话状态
- 管理工作流步骤

## 会话目录结构 (v2.0)

```
data/sessions/{session_id}/
├── input/              # 用户输入
├── output/             # 最终输出（所有版本）
├── work/               # 工作目录
│   ├── step_01_{action}/
│   ├── step_02_{action}/
│   └── ...
├── config/             # 配置文件
├── history/            # 版本历史
│   └── snapshots/
├── state.json          # 会话状态（v2.0 schema）
└── meta.json           # 会话元数据
```

## 命名规范

- **会话 ID**: `{YYYYMMDD}_{HHmmss}_{xxxx}`（自动生成或手动指定）
- **输入文件**: `{type}_{index}.{ext}` (如 `img_a.png`, `bg_a.jpg`)
- **步骤目录**: `step_{NN}_{action}/` (如 `step_01_extract/`)
- **步骤结果**: `{action}_{NNN}.png` (如 `extract_001.png`)
- **最终输出**: `final_v{NNN}.png` (如 `final_v001.png`)

## 执行

### 创建新会话（自动生成 ID）

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action create \
  --template fresh_blue_pink \
  --task-type poster \
  --input photo.png \
  --input-type img
```

### 创建新会话（指定 ID）

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action create \
  --session-id 20260208_153042_a7b2 \
  --template fresh_blue_pink \
  --task-type poster \
  --input photo.png \
  --input-type img
```

### 加载会话

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action load \
  --session-id 20260208_153042_a7b2
```

### 查看状态

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action status \
  --session-id 20260208_153042_a7b2
```

### 添加工作流步骤

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action add-step \
  --session-id 20260208_153042_a7b2 \
  --action-type extract
```

### 记录步骤执行结果

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action add-execution \
  --session-id 20260208_153042_a7b2 \
  --step 1 \
  --file "work/step_01_extract/extract_001.png"
```

### 添加输出版本

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action add-output \
  --session-id 20260208_153042_a7b2 \
  --file "output/final_v001.png" \
  --step 2
```

### 回滚步骤执行

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action rollback-step \
  --session-id 20260208_153042_a7b2 \
  --step 1 \
  --seq 1
```

### 回滚输出版本

```bash
python .cursor/skills/session-manager/scripts/manager.py \
  --action rollback-output \
  --session-id 20260208_153042_a7b2 \
  --version v001
```

## 任务类型

- `poster` - 海报设计
- `edit` - 图片编辑
- `generate` - AI 生成
- `collage` - 拼图合成
- `text` - 纯文字排版
- `enhance` - 图片增强

## 输入类型

- `img` - 通用图片
- `bg` - 背景图
- `fg` - 前景图
- `ref` - 参考图
- `mask` - 蒙版

## 版本控制

版本记录、历史查看和回滚功能由 **order-history-manager** 提供：

```bash
# 查看历史
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 20260208_153042_a7b2 --action list

# 回滚版本
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 20260208_153042_a7b2 --action rollback --version v002
```

## 参考

- [状态 Schema 说明](references/STATE_SCHEMA.md)
- [命名规范](../../../docs/NAMING_SPEC.md)
- [order-history-manager](../order-history-manager/SKILL.md) - 版本控制
