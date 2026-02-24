---
name: order-history-manager
description: |
  【系统级强制 Skill】版本控制：版本记录、操作日志、回溯支持。
  每次用户操作结束后必须调用 commit，无论成功或失败。
  禁止任何流程在未调用该 skill 的情况下 return。
  触发词：记录版本、保存历史、commit、查看历史、回滚。
compatibility: Python 3.9+
metadata:
  layer: foundation
  version: "2.1"
  author: auto-design
  created: "2026-02-05"
  mandatory: true
---

# Order History Manager

**系统级强制性横切能力**：统一管理会话的**版本控制**，包括版本节点、操作日志、API 调用记录。

> **职责边界**：
> - session-manager = 会话生命周期管理（create/load/save/status）
> - order-history-manager = 版本控制（commit/rollback/log）

## 核心约束

1. **强制调用** - 每次用户操作结束后必须调用 `commit`
2. **无论成败** - 成功或失败都要记录版本
3. **禁止绕过** - 任何流程在未调用该 skill 的情况下禁止 return

## 存储结构

```
data/sessions/{session_id}/
├── history/
│   ├── versions.jsonl       # 版本历史（每次 commit 一条）
│   ├── operations.jsonl     # 操作日志（步骤级别）
│   ├── api_calls.jsonl      # API 调用记录
│   └── snapshots/
│       ├── v001/
│       │   ├── state.json
│       │   └── output.png
│       └── ...
└── state.json
```

## 版本记录格式

```json
{
  "version_id": "v003",
  "ts": "2026-02-05T12:00:00",
  "instruction": {
    "raw_text": "柯基大一点",
    "parsed_intent": {"target": "subject_a", "operation": "scale"}
  },
  "operations": [
    {"step": "composition", "action": "apply_layout", "duration_ms": 150, "status": "success"}
  ],
  "result": {
    "status": "success",
    "output_path": "output/final.png",
    "snapshot_path": "history/snapshots/v003/"
  },
  "changes": {
    "subject_a.scale": {"from": 0.30, "to": 0.35}
  }
}
```

## 执行

### 提交版本（强制）

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action commit \
  --instruction "柯基大一点" \
  --status success \
  --output output/final.png \
  --changes '{"subject_a.scale": {"from": 0.30, "to": 0.35}}'
```

### 记录操作步骤

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action log-operation \
  --step extraction \
  --operation run_extraction \
  --params '{"input": "pet_a.png"}' \
  --duration 2500 \
  --status success
```

### 记录 API 调用

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action log-api \
  --api replicate \
  --model birefnet \
  --duration 2500 \
  --status success \
  --cost 0.0023
```

### 查看历史

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action list \
  --limit 10
```

### 查看摘要

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action summary
```

### 回滚

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id 001 \
  --action rollback \
  --version v002
```

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --session-id | str | 是 | 会话ID |
| --action | str | 是 | commit/log-operation/log-api/list/summary/rollback/current |
| --instruction | str | commit | 用户指令原文 |
| --status | str | commit/log | success/failed |
| --output | str | 成功时 | 输出文件路径 |
| --error | str | 失败时 | 错误信息 |
| --changes | str | 否 | 变更内容(JSON) |
| --step | str | log-operation | 处理步骤 |
| --operation | str | log-operation | 操作名称 |
| --params | str | 否 | 操作参数(JSON) |
| --api | str | log-api | API 名称 |
| --model | str | log-api | 模型名称 |
| --duration | int | 否 | 执行时长(毫秒) |
| --cost | float | 否 | 费用估算 |
| --version | str | rollback | 目标版本号 |
| --limit | int | list | 返回条数 |

## 编辑任务的 changes 记录（重要）

编辑任务时，Agent 必须记录完整的参数变更：

### 参数修改（大小/位置）

```bash
# 先读取当前参数（通过 get-edit-context）
# 当前: scale=0.62, anchor=[0.5, 0.5]

# 执行修改后
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id xxx \
  --action commit \
  --instruction "柯基大一点" \
  --status success \
  --output output/final.png \
  --changes '{"subjects[0].scale": {"from": 0.62, "to": 0.68}}'
```

### 图片编辑（使用 API）

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id xxx \
  --action commit \
  --instruction "给宠物加红色帽子" \
  --status success \
  --output output/final_with_hat.png \
  --changes '{"edit_type": "image_edit", "api": "nano-banana-pro", "prompt": "Add a red hat...", "subjects[0].scale": {"from": 0.65, "to": 0.60}}'
```

### changes 字段格式

```json
{
  "edit_type": "param_adjust | image_edit | text_change",
  "subjects[0].scale": {"from": 0.62, "to": 0.68},
  "subjects[0].anchor": {"from": [0.5, 0.5], "to": [0.5, 0.55]},
  "text_layers[0].content": {"from": "旧文字", "to": "新文字"},
  "api": "nano-banana-pro",
  "prompt": "编辑时使用的 prompt"
}
```

## 集成示例

```python
from lib.utils.history_manager import HistoryManager

history = HistoryManager(session_id)

# 记录操作步骤（可选，用于详细追踪）
history.log_operation("extraction", "run_birefnet", params={"input": "pet.png"}, duration_ms=2500)
history.log_api("replicate", "birefnet", duration_ms=2500, cost=0.002)

try:
    result = run_pipeline(...)
    
    # 【强制】提交成功版本
    history.commit(
        instruction="柯基大一点",
        status="success",
        output_path="output/final.png",
        changes={"subjects[0].scale": {"from": 0.62, "to": 0.68}}
    )
except Exception as e:
    # 【强制】提交失败版本
    history.commit(
        instruction="柯基大一点",
        status="failed",
        error=str(e)
    )
    raise
```

## 禁止的模式

```python
# ❌ 禁止：未 commit 就 return
def process():
    result = do_something()
    return result

# ✅ 正确：必须先 commit
def process():
    result = do_something()
    history.commit(...)
    return result
```

## Notes

- 每个版本创建独立快照，支持完整回滚
- 版本号自动递增：v001, v002, v003...
- 失败版本也记录，便于问题追踪
- 回滚操作本身也会创建新版本
- `log-operation` 和 `log-api` 是可选的详细记录，`commit` 是强制的
