# 状态 Schema 说明

本文档定义会话状态文件的数据结构。

---

## Schema 版本

| 版本 | 说明 |
|------|------|
| 1.0 | 旧版本（中文命名、绝对路径） |
| 2.0 | 新版本（英文命名、相对路径、不覆盖模式） |

Agent 读取时应检测 `schema_version` 字段，写入时统一使用 2.0 格式。

---

## state.json (v2.0)

> **核心原则**: 所有输出不覆盖，全部新增保留

```json
{
  "schema_version": "2.0",
  "session_id": "20260208_153042_a7b2",
  "task_type": "poster",
  "template_id": "fresh_blue_pink",
  "created_at": "2026-02-08T15:30:42",
  "updated_at": "2026-02-08T16:45:30",
  
  "input": {
    "files": ["input/img_a.png", "input/bg_a.jpg"],
    "user_text": "小猫"
  },
  
  "workflow": {
    "current_step": 3,
    "steps": [
      {
        "step": 1,
        "action": "extract",
        "status": "completed",
        "executions": [
          {"seq": 1, "file": "work/step_01_extract/extract_001.png", "ts": "2026-02-08T15:31:00"},
          {"seq": 2, "file": "work/step_01_extract/extract_002.png", "ts": "2026-02-08T15:35:00"}
        ],
        "current": "work/step_01_extract/extract_002.png"
      },
      {
        "step": 2,
        "action": "compose",
        "status": "completed",
        "executions": [
          {"seq": 1, "file": "work/step_02_compose/compose_001.png", "ts": "2026-02-08T15:40:00"}
        ],
        "current": "work/step_02_compose/compose_001.png"
      },
      {
        "step": 3,
        "action": "layout",
        "status": "in_progress",
        "executions": [
          {"seq": 1, "file": "work/step_03_layout/layout_001.png", "ts": "2026-02-08T15:45:00"},
          {"seq": 2, "file": "work/step_03_layout/layout_002.png", "ts": "2026-02-08T15:50:00"}
        ],
        "current": "work/step_03_layout/layout_002.png"
      }
    ]
  },
  
  "output": {
    "versions": [
      {"version": "v001", "file": "output/final_v001.png", "ts": "2026-02-08T15:42:00", "from_step": 2},
      {"version": "v002", "file": "output/final_v002.png", "ts": "2026-02-08T15:48:00", "from_step": 3},
      {"version": "v003", "file": "output/final_v003.png", "ts": "2026-02-08T15:52:00", "from_step": 3}
    ],
    "current": "v003",
    "current_file": "output/final_v003.png"
  }
}
```

### v2.0 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| schema_version | string | Schema 版本 (2.0) |
| session_id | string | 会话 ID (格式: YYYYMMDD_HHMMSS_xxxx) |
| task_type | string | 任务类型: poster/edit/generate/collage/text/enhance |
| template_id | string | 使用的模板 ID |
| created_at | string | 创建时间 (ISO 8601) |
| updated_at | string | 更新时间 (ISO 8601) |
| input | object | 输入信息 |
| input.files | array | 输入文件相对路径列表 |
| input.user_text | string | 用户文本 |
| workflow | object | 工作流信息 |
| workflow.current_step | int | 当前步骤编号 |
| workflow.steps | array | 步骤列表 |
| output | object | 输出信息 |
| output.versions | array | 输出版本列表 |
| output.current | string | 当前版本号 |
| output.current_file | string | 当前输出文件路径 |

### workflow.steps[] 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| step | int | 步骤编号 |
| action | string | 动作类型 |
| status | string | 状态: pending/in_progress/completed |
| executions | array | 执行记录列表（不覆盖模式） |
| current | string | 当前使用的结果文件路径 |

### executions[] 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| seq | int | 执行序号 |
| file | string | 结果文件相对路径 |
| ts | string | 时间戳 |

### output.versions[] 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| version | string | 版本号 (v001, v002...) |
| file | string | 输出文件相对路径 |
| ts | string | 时间戳 |
| from_step | int | 来源步骤编号 |

### action 动作类型

| action | 说明 |
|--------|------|
| extract | 抠图/提取 |
| edit | 编辑 |
| generate | 生成 |
| compose | 合成 |
| layout | 排版 |
| enhance | 增强 |
| resize | 缩放 |
| adjust | 调整 |
| crop | 裁剪 |
| transform | 变换 |

---

## state.json (v1.0) - 向后兼容

```json
{
  "version": "1.0",
  "session_id": "001",
  "template_id": "template01",
  "created_at": "2026-02-04T10:00:00Z",
  "updated_at": "2026-02-04T10:30:00Z",
  "mode": "double",
  "input_files": ["pet_a.png", "pet_b.png"],
  "current": {
    "subjects": {
      "a": { "scale": 0.28, "anchor": [0.36, 0.5] },
      "b": { "scale": 0.32, "anchor": [0.64, 0.5] }
    },
    "output_path": "output/final.png"
  },
  "history": [
    {
      "timestamp": "2026-02-04T10:15:00Z",
      "action": "initial",
      "params": { "mode": "double" },
      "snapshot_id": "snap_001"
    }
  ]
}
```

### v1.0 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| version | string | Schema 版本 (1.0) |
| session_id | string | 会话 ID |
| template_id | string | 使用的模板 ID |
| created_at | string | 创建时间 (ISO 8601) |
| updated_at | string | 更新时间 (ISO 8601) |
| mode | string | 布局模式: single/double/triple |
| input_files | array | 输入文件名列表 |
| current | object | 当前参数状态 |
| history | array | 操作历史 |

---

## meta.json

会话元数据（两个版本通用）。

```json
{
  "session_id": "20260208_153042_a7b2",
  "created_at": "2026-02-08T15:30:42",
  "updated_at": "2026-02-08T16:45:30",
  "template_id": "fresh_blue_pink",
  "task_type": "poster",
  "schema_version": "2.0",
  "status": "completed",
  "total_iterations": 5,
  "total_api_calls": 12,
  "total_cost_estimate": 0.15,
  "tags": ["poster", "cat"],
  "user_satisfaction": null,
  "notes": ""
}
```

### 状态值

| 状态 | 说明 |
|------|------|
| pending | 等待处理 |
| processing | 处理中 |
| completed | 已完成 |
| failed | 处理失败 |

---

## 目录结构对比

### v1.0 目录结构
```
data/sessions/{session_id}/
├── input/
├── output/versions/
├── process/
│   ├── extraction/
│   ├── composition/
│   └── debug/
├── logs/
├── state.json
├── meta.json
├── instructions.json
└── edit_log.json
```

### v2.0 目录结构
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
└── state.json
```

---

## Agent 使用示例

### 检测 Schema 版本
```python
state = load_state(session_id)
schema_version = state.get("schema_version", "1.0")

if schema_version == "2.0":
    # 使用新格式
    workflow = state["workflow"]
    current_step = workflow["current_step"]
else:
    # 向后兼容旧格式
    mode = state.get("mode")
```

### 获取当前步骤结果
```python
# v2.0
step_info = state["workflow"]["steps"][step_num - 1]
current_file = step_info["current"]
```

### 获取所有执行历史
```python
# v2.0
step_info = state["workflow"]["steps"][0]
all_executions = step_info["executions"]
# [{"seq": 1, "file": "...", "ts": "..."}, ...]
```

### 获取当前输出版本
```python
# v2.0
current_version = state["output"]["current"]
current_file = state["output"]["current_file"]
```
