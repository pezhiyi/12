# Auto Design v1.1 全局说明

> 项目名称：Auto Design v1.1
> 编排器版本：v4.0（三层架构重构版）
> 智能选择版本：v4.2
> 文档更新日期：2026-02-09

---

## 一、系统总体架构

### 1.1 四层架构模型

```mermaid
graph TB
    subgraph entry[入口层 Entry]
        orchestrator[design-orchestrator<br/>主编排器]
    end
    
    subgraph capability[能力层 Capability]
        extraction[subject-extraction<br/>主体抠图]
        composition[layer-composition<br/>图层合成]
        textlayout[text-layout<br/>文字排版]
        generator[image-generator<br/>AI图像编辑]
        enhancement[image-enhancement<br/>图像增强]
        analyzer[visual-analyzer<br/>视觉分析]
    end
    
    subgraph foundation[基础层 Foundation]
        session[session-manager<br/>会话管理]
        history[order-history-manager<br/>版本控制]
        template[template-loader<br/>模板加载]
    end
    
    subgraph meta[元层 Meta]
        creator[skill-creator<br/>Skill创建工具]
    end
    
    entry --> capability
    capability --> foundation
    foundation --> meta
```

### 1.2 核心设计理念

| 角色 | 类比 | 职责 | 特点 |
|------|------|------|------|
| **模板** | 指导手册 | 定义目标、参数范围、约束 | 被动、声明式 |
| **Skill** | 工具/机器 | 提供可执行能力 | 被动、被调用 |
| **Agent** | 大脑/决策者 | 理解需求、选工具、做决策 | 主动、决策式 |

**核心原则**：

- **模板驱动（最重要）**：执行流程、API 选择、prompt 内容都由模板 `pipeline.steps` 定义，Agent 不自己决定
- Agent 决策：Agent 理解需求、按模板执行、做质量判断
- Skill 被动：Skill 提供能力，等待 Agent 调用
- 配置驱动：通过模板配置控制设计参数和工作流

### 1.3 模板驱动的核心理念（必须理解）

**抠图、编辑操作的 API 和参数都来自模板，不是 Agent 自己决定的！**

```
模板 config.json
    │
    └── pipeline.steps[]
            │
            ├── step_1: api="/api/basic-remove-bg", params={...}
            │           ↑ 模板定义用什么 API
            │
            ├── step_2: api="/api/flux-2-pro-edit", params.prompt="..."
            │           ↑ 模板定义用什么编辑 API 和 prompt
            │
            └── step_3: api="/api/biref-remove-bg", params={...}
                        ↑ 模板定义最后抠图用什么 API
```

**模板 pipeline.steps 示例**（fresh_blue_pink）：

| 步骤 | API | 用途 | 参数来源 |
|------|-----|------|----------|
| step_1 | `/api/basic-remove-bg` | 基础背景识别抠图 | 模板定义 |
| step_2 | `/api/flux-2-pro-edit` | 语义编辑（移除身体只保留头部） | 模板定义 prompt |
| step_3 | `/api/biref-remove-bg` | BiRefNet 高精度抠图 | 模板定义 |

**模板定义 vs Agent 决定**：

| 内容 | 来源 | 说明 |
|------|------|------|
| 执行步骤和顺序 | **模板定义** | `pipeline.steps[].order` |
| 用什么 API | **模板定义** | `pipeline.steps[].api` |
| prompt 内容 | **模板定义** | `pipeline.steps[].params.prompt` |
| scale 参考值 | **模板提供** | `layout.subjects[].scale` 作为基准 |
| anchor 参考值 | **模板提供** | `layout.subjects[].anchor` 作为基准 |
| scale 最终值 | **Agent 决定** | 读取模板参考值 + 分析图片 → 调整 |
| anchor 最终值 | **Agent 决定** | 读取模板参考值 + 分析图片 → 调整 |
| 是否需要重试 | **Agent 决定** | 根据输出质量判断 |
| 模型升级 | **Agent 决定** | 同类型 API 中选择更强模型 |

**Agent 的职责是**：

1. 读取模板 pipeline.steps（了解执行什么 API 和 prompt）
2. **读取模板 layout.subjects 参考值**（scale、anchor 的基准）
3. **分析输入图片，根据模板参考值 + 图片特征调整参数**
4. 按 order 顺序执行每个步骤
5. 检查每步输出质量，根据图片特征可能升级模型

**Agent 不应该**：

- ❌ 自己决定用什么 API（模板已定义）
- ❌ 自己写 prompt（首次执行时，模板已定义）
- ❌ 跳过模板定义的步骤
- ❌ 改变步骤顺序
- ❌ 不看模板参考值就随意设置参数

---

## 二、编排器（design-orchestrator）

### 2.1 三层内部架构

```
入口层 (Entry)
├── main() → 解析参数 → 路由到执行层
│
执行层 (Execution)
├── step_analyze() / step_extract() / step_compose() / step_text() / ...
│   每个方法职责单一，只做一件事
│
基础层 (Foundation)
├── ConfigManager    # 配置管理（读取模板）
├── StateManager     # 状态管理（会话状态）
└── CheckpointManager # 检查点管理（质量验证）
```

### 2.2 核心功能

1. **模板识别**：识别并匹配模板（id/name/aliases）
2. **Pipeline 执行**：按模板定义的 `pipeline.steps` 顺序执行（**API 和参数都来自模板**）
3. **智能选择**：根据图片分析可能微调模型选择（但 API 类型和 prompt 仍来自模板）
4. **检查点机制**：每步执行后返回 checkpoint，Agent 必须执行检查
5. **增量更新**：支持编辑任务，从失败点恢复

### 2.3 模板 pipeline.steps 驱动执行（核心）

**执行逻辑**：编排器读取模板 `pipeline.steps[]`，按 `order` 顺序执行每个步骤。

**每个步骤包含**：

```json
{
  "id": "subject_1_step_2",
  "order": 2,
  "type": "editing",
  "api": "/api/flux-2-pro-edit",    // ← 模板定义用什么 API
  "name": "语义编辑 (Flux 2 Pro)",
  "params": {
    "prompt": "Remove everything except the pet's head..."  // ← 模板定义 prompt
  }
}
```

**API 映射表**（模板 api → 实际执行）：

| 模板 api | 执行方法 | 说明 |
|----------|----------|------|
| `/api/basic-remove-bg` | rembg 抠图 | 基础背景移除 |
| `/api/flux-2-pro-edit` | Flux 2 Pro 编辑 | 语义编辑（使用模板定义的 prompt） |
| `/api/flux-kontext-edit` | Flux 编辑 | 语义编辑 |
| `/api/biref-remove-bg` | BiRefNet 抠图 | 高精度抠图 |
| `/api/nano-banana` | nano-banana 编辑 | 快速编辑 |
| `/api/nano-banana-pro` | nano-banana-pro 编辑 | 高质量编辑 |

**智能选择机制**：在保持模板定义的 API 类型和 prompt 基础上，根据图片分析可能升级模型：

- 模板定义 Flux → 图片边界模糊 → 智能选择 nano-banana-pro（边缘处理更强）
- 但 prompt 内容仍然使用模板定义的

### 2.4 标准执行流程

```
Step 0: 模板识别
  python orchestrate.py --step resolve-template --session-id <id> --template-hint "用户输入"
  → 返回: template_id, config_path, pipeline_steps[]

Step 1: Agent 读取模板配置（强制！！！）
  Read: templates/{template_id}/config.json
  
  【必须查看】：
  - pipeline.steps[] → 有几个步骤？每步用什么 API？prompt 是什么？
  - _agent_summary   → extraction_target 是什么？（head/body/...）
  - template_meta    → subject_hint 有什么要求？
  
  【这里决定了】：
  - 用什么 API 抠图/编辑 → 模板 pipeline.steps[].api
  - prompt 内容 → 模板 pipeline.steps[].params.prompt
  - 执行顺序 → 模板 pipeline.steps[].order

Step 2+: 按 pipeline.steps 顺序执行（使用模板定义的 API 和参数）
  python orchestrate.py --step pipeline-action --session-id <id> --action-id <step_id>
  
  【执行的是】：模板定义的 API，使用模板定义的参数
  → 每步检查输出，满意后继续下一个 step_id

Step N: 合成 + 文字
  python orchestrate.py --step compose --session-id <id> --scale 0.5 --anchor 0.5,0.5
  python orchestrate.py --step text --session-id <id> --text-b64 "xxx"
```

**关键强调**：

- 抠图用什么 API → **模板定义**（如 `/api/biref-remove-bg`）
- 编辑用什么 API → **模板定义**（如 `/api/flux-2-pro-edit`）
- 编辑的 prompt → **模板定义**（如 "Remove everything except the pet's head..."）
- Agent 不自己决定这些，只是执行模板定义的步骤

### 2.5 可用步骤（--step 参数）

| 步骤 | 说明 | 主要用途 |
|------|------|----------|
| `resolve-template` | 模板识别 | 首步必执行 |
| `prepare` | 准备阶段 | 获取完整配置 |
| `analyze` | 图片分析 | 生成智能推荐 |
| `pipeline-action` | 执行 pipeline 步骤 | 按模板定义执行 |
| `extract` | 抠图 | 背景移除 |
| `compose` | 合成 | 图层合成 |
| `text` | 文字 | 文字渲染 |

### 2.6 智能选择机制（v4.2）

**注意**：智能选择是在**模板定义的 API 类型**基础上微调模型，不是完全替换模板定义。

系统根据 **图片难度 + 模板参考** 自动选择最优模型：

| 图片难度 | 模板是 Flux | 模板是 Nano | 选择理由 |
|----------|-------------|-------------|----------|
| **easy** | flux-dev | nano-banana | 简单图片，成本优化 |
| **medium** | flux-2-pro | nano-banana | 保持模板偏好 |
| **hard** + 边界模糊 | nano-banana-pro | nano-banana-pro | 边缘处理能力更强 |

**重要强调**：

- 智能选择只调整**同类型 API 中的具体模型**
- **prompt 内容仍然使用模板定义的**，不会被智能选择修改
- 如果模板定义用 Flux 编辑，智能选择可能升级到 flux-2-pro，但 prompt 不变

---

## 三、能力层 Skill 详解

**重要说明**：以下 Skill 是底层能力工具。实际使用时，**通过编排器的 `--step pipeline-action` 调用**，API 类型和参数（包括 prompt）来自模板 `pipeline.steps`。Agent 通常不直接调用这些 Skill 脚本。

### 3.1 subject-extraction（主体抠图）

**核心功能**：从图片中抠出主体，移除背景，输出透明 PNG

**模板驱动**：抠图 API 的选择（birefnet/rembg/其他）由模板 `pipeline.steps[].api` 定义

**命令示例**：

```bash
python .cursor/skills/subject-extraction/scripts/extract.py \
  --input <输入路径> \
  --output-dir <输出目录> \
  --model birefnet
```

**支持模型**：

- `birefnet`：专业级、高分辨率、精细边缘（$0.087）
- `background-remover-851`：标准、快速（$0.00053）

**输出格式**：透明 PNG（命名：`extract_{NNN}.png`）

---

### 3.2 image-generator（AI 图像编辑）

**核心功能**：使用 Replicate API 编辑和生成图像，支持智能抠图（语义理解）

**模板驱动**：

- 编辑 API 的选择由模板 `pipeline.steps[].api` 定义（如 `/api/flux-2-pro-edit`）
- **prompt 内容由模板 `pipeline.steps[].params.prompt` 定义**
- **Agent 不自己写 prompt**，使用模板定义的 prompt

**底层命令**（由编排器调用，prompt 来自模板）：

```bash
python .cursor/skills/image-generator/scripts/edit.py \
  --input <输入路径> \
  --prompt-b64 <Base64编码的prompt>  # ← prompt 来自模板定义
  --model nano-banana \
  --out-dir <输出目录>
```

**支持模型**：

| 模型 | 费用 | 特点 | 适用场景 |
|------|------|------|----------|
| nano-banana | $0.02 | 中文支持、性价比高 | 快速编辑、智能抠图 |
| nano-banana-pro | $0.08 | 4K输出、优秀文字 | 专业设计、高清输出 |
| flux-2-pro | $0.045 | 角色一致性、JSON控制 | 精确文字、角色一致 |
| flux-dev | $0.025 | 通用编辑 | 开发测试 |

**重要限制**：

- 无法输出透明背景
- Prompt 禁止写 "transparent background"
- 如需透明背景：编辑后 → subject-extraction 抠图

---

### 3.3 layer-composition（图层合成）

**核心功能**：将抠图结果合成到模板背景上，支持多主体布局

**命令示例**：

```bash
# 分析模式（推荐先执行）
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects <主体路径> --background <背景路径> --analyze --safe-area 0.65

# 合成模式
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects <主体1> <主体2> --background <背景> \
  --scales 0.3 0.35 --anchors 0.35,0.5 0.65,0.5 --output-dir <输出>
```

**关键参数**：

- `scale`：主体缩放比例
- `anchor`：主体放置位置 [x, y]（0-1 归一化）
- `--analyze`：分析主体形状，推荐 scale 值

**输出格式**：PNG 合成图（命名：`compose_{NNN}.png`）

---

### 3.4 text-layout（文字排版）

**核心功能**：路径文字渲染，支持圆形、弧形、波浪、直线四种路径

**命令示例**：

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config config.json
```

**路径类型**：

- `circular`：圆形文字（完整圆环）
- `arc`：弧形文字（部分圆弧）
- `wave`：波浪文字（正弦曲线）
- `line/straight`：直线文字

**关键参数**：

- `designCanvasSize`：设计时画布尺寸（用于自动缩放）
- `autoAdjust`：自动调整间距填满 360 度
- `radius_percent`：圆形/弧形半径百分比

---

### 3.5 image-enhancement（图像增强）

**核心功能**：使用 AI 增强图片质量，支持超分辨率

**命令示例**：

```bash
python .cursor/skills/image-enhancement/scripts/enhance.py \
  --input <输入路径> --output <输出路径> --scale 2
```

**支持模型**：

- `real-esrgan`：通用超分（$0.01）
- `gfpgan`：人脸修复
- `swinir`：细节增强

---

### 3.6 visual-analyzer（视觉分析）

**核心功能**：图片分析辅助工具（Isaac 0.1 VLM），提供数据和建议

**命令示例**：

```bash
# 前置分析
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --image <图片路径> --session-id <id>

# 最终检测
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --mode final_check --image <最终图路径> --session-id <id>
```

**分析结果**：

- 头部位置、大小、清晰度
- 头身边界是否模糊
- 背景复杂度
- 抠图难度评估
- 模型建议和 prompt 提示

---

## 四、基础层 Skill 详解

### 4.1 session-manager（会话管理）

**核心功能**：管理设计会话的生命周期

**主要命令**：

```bash
# 创建会话
python .cursor/skills/session-manager/scripts/manager.py \
  --action create --session-id <id> --template <id>

# 加载会话
--action load --session-id <id>

# 查看状态
--action status --session-id <id>
```

### 4.2 order-history-manager（版本控制）【强制】

**核心功能**：系统级强制 Skill，统一版本控制

**强制约束**：每次用户操作结束后必须调用 `commit`

**主要命令**：

```bash
# 提交版本（强制）
--action commit --session-id <id> --instruction <text> --status <success/failed>

# 查看历史
--action list --session-id <id>

# 回滚
--action rollback --session-id <id> --version <version>
```

### 4.3 template-loader（模板加载）

**核心功能**：加载和验证模板配置，根据主体数量自动选择变体

**主要命令**：

```bash
# 获取变体配置（推荐）
--action variant --template <id> --subject-count <n>

# 获取摘要
--action summary --template <id>

# 列出所有模板
--action list
```

---

## 五、会话与文件规范

### 5.1 会话目录结构

```
data/sessions/{session_id}/
├── input/                    # 输入文件（只读）
│   └── {original_name}.png
├── process/                  # 中间处理文件
│   ├── extraction/           # 抠图输出
│   │   ├── edit_001.png      # 编辑 API 输出
│   │   └── head_001.png      # BiRefNet 抠图结果
│   ├── composition/          # 合成输出
│   │   └── compose_001.png
│   └── text/                 # 文字渲染输出
│       └── layout_001.png
├── output/                   # 最终输出
│   └── {session}_{variant}_{version}.png
├── history/                  # 版本历史
│   ├── versions.jsonl
│   ├── operations.jsonl
│   └── snapshots/v001/
├── state.json                # 当前状态
└── text_input.json           # 文字输入
```

### 5.2 文件命名规范

| 步骤 | 前缀 | 示例 |
|------|------|------|
| 编辑 API | `edit_` | `edit_001.png` |
| 抠图 | `head_` | `head_001.png` |
| 合成 | `compose_` | `compose_001.png` |
| 文字 | `layout_` | `layout_001.png` |

---

## 六、模板系统

### 6.1 模板目录结构

```
templates/{template_id}/
├── config.json              # 基础配置
├── variants/                # 变体配置
│   ├── single.json         # 1 个主体
│   ├── double.json         # 2 个主体
│   └── triple.json         # 3 个主体
├── backgrounds/            # 背景图
├── elements/               # 装饰元素
├── text/                   # 文字预设
└── references/             # 参考图和检查点配置
    ├── references.json
    └── single_example.png
```

### 6.2 config.json 核心区块

| 区块 | 说明 | 关键字段 |
|------|------|----------|
| `template_meta` | 模板元信息 | category, subject_type, target_product |
| `pipeline` | 处理流程 | steps[], 每步包含 api, params, checkpoint |
| `canvas` | 画布配置 | width, height, shape, background_color |
| `layout` | 布局配置 | subjects[], safe_area |
| `layers` | 图层配置 | background, subjects, frame, text |
| `text` | 文字配置 | headers[], pathType, fontSize |
| `_agent_summary` | Agent 提示 | workflow, extraction_target, decisions |

---

## 七、API 层

### 7.1 分层路由架构

```
lib/api/
├── README.md                # Agent 入口，任务路由
├── base_client.py           # 基础客户端
├── replicate_client.py      # Replicate API 封装
├── models_config.py         # 模型配置
├── background_removal/      # 背景移除 API
│   ├── birefnet.py
│   └── background_remover_851.py
├── image_editing/           # 图像编辑 API
│   ├── nano_banana.py
│   ├── nano_banana_pro.py
│   ├── flux_2_pro.py
│   └── flux_dev.py
└── image_understanding/     # 图像理解 API
    └── isaac.py
```

### 7.2 模型费用速查

| 模型 | 费用 | 主要用途 |
|------|------|----------|
| nano-banana | $0.02 | 快速编辑、智能抠图 |
| nano-banana-pro | $0.08 | 4K 输出、专业设计 |
| flux-2-pro | $0.045 | 精确文字、角色一致 |
| birefnet | $0.087 | 高精度抠图 |
| real-esrgan | $0.01 | 图像增强 |
| isaac-0.1 | $0.01 | 图像分析 |

---

## 八、检查点机制（核心强制）

### 8.1 三个强制检查点

| 检查点 | 触发时机 | 检查内容 |
|--------|----------|----------|
| `after_extraction` | 抠图后 | 边缘质量、背景残留、特征完整 |
| `after_composition` | 合成后 | 主体位置、大小、是否被遮挡 |
| `after_text` | 文字后 | 整体效果、文字是否遮挡主体 |

### 8.2 检查点执行流程

```
1. 读取当前输出图片（Read 工具）【强制】
2. 读取参考图（checkpoint.reference_image）【强制】
3. 按 must_check 逐项检查【强制】
4. 按 required_output_format 输出判断【强制】
5. 触发 must_rollback_if 条件 → 必须回退【强制】
```

### 8.3 禁止的敷衍结论

- "差不多" / "还行" / "基本符合" / "问题不大" / "凑合"

---

## 九、技术规范

### 9.1 PowerShell 命令规范

```powershell
# 禁止（PowerShell 5.x 不支持 &&）
cd "d:\project" && python script.py

# 正确
cd "d:\project"
python script.py
```

### 9.2 中文参数传递

```bash
# 禁止
python script.py --text "爱我中华"

# 正确（Base64）
python script.py --text-b64 54ix5oiR5Lit5Y2O

# 正确（配置文件）
python script.py --config config.json
```

### 9.3 路径规范

```bash
# 禁止相对路径
--input data/sessions/023/input/pet.png

# 必须绝对路径
--input D:\auto_design_v1.1\data\sessions\023\input\pet.png
```

---

## 十、Agent 判断与决策机制（核心）

### 10.1 Agent 核心职责与边界

Agent 是智能决策者，但**决策范围受模板约束**。

**Agent 决定的**（基于模板参考值 + 图片分析）：

| 决策类型 | 说明 |
|----------|------|
| **scale 最终值** | 读取模板参考值 + 图片分析 → 调整 |
| **anchor 最终值** | 读取模板参考值 + 图片分析 → 调整 |
| 质量判断 | 输出是否符合要求 |
| 是否回退 | 发现问题是否需要重试 |
| 模型升级 | 在同类型 API 中选择更强的模型 |

**Agent 不决定的**（由模板定义）：

| 配置项 | 来源 |
|--------|------|
| 用什么 API | 模板 `pipeline.steps[].api` |
| prompt 内容 | 模板 `pipeline.steps[].params.prompt` |
| 执行步骤和顺序 | 模板 `pipeline.steps[].order` |
| 抠什么部位 | 模板 `_agent_summary.extraction_target` |

**核心职责**：

| 阶段 | Agent 职责 |
|------|-----------|
| 任务启动 | 读取模板配置（API、prompt、**参考值**）、查看参考图、分析输入图 |
| 参数决定 | **根据模板参考值 + 图片分析**，决定 scale/anchor 最终值 |
| 每步执行后 | 使用模板定义的 API 执行、传入调整后的参数、查看输出结果、判断质量 |
| 最终输出前 | 查看最终结果、输出检查清单 |

### 10.2 任务类型识别

Agent 需根据用户输入判断任务类型：

| 特征 | 任务类型 | 执行方式 |
|------|----------|----------|
| 图片路径 + 模板 | **新建** | 完整 pipeline |
| 会话ID + 调整词（大一点/往左） | **编辑** | 增量更新 |
| 会话ID + 新增词（加一个/添加） | **新增** | 创建图层 + 渲染 |
| 检查/验证/看看 | **验证** | 视觉检查 |

### 10.3 操作对象定位

```
# 主体定位
"柯基大一点"     → subjects[0] 或 label="柯基"
"第一个主体"     → subjects[0]

# 文字定位
"文字大一点"     → text.headers[0]
"88 改成 99"     → 定位 content="88" 的文字层

# 装饰定位
"边框粗一点"     → layers.frame
"背景换白色"     → layers.background
```

### 10.4 调整幅度映射

| 用户表述 | 调整幅度 | 示例 |
|----------|----------|------|
| "一点" | ±5-10% | scale: 0.5 → 0.55 |
| "稍微" | ±2-5% | scale: 0.5 → 0.525 |
| "很多"/"大幅" | ±20-30% | scale: 0.5 → 0.65 |
| 具体数值 | 绝对值 | "0.6" → scale: 0.6 |

### 10.5 方向映射

| 用户表述 | 参数 | 调整 |
|----------|------|------|
| "往左" | anchor.x | -5% |
| "往右" | anchor.x | +5% |
| "往上" | anchor.y | -5% |
| "往下" | anchor.y | +5% |
| "居中" | anchor | [0.5, 0.5] |

### 10.6 编辑任务决策流程（增量更新场景）

**注意**：这里的"编辑任务"是指用户对已完成设计的修改请求（如"大一点"、"换个颜色"），不是首次执行时的 pipeline 步骤。

**首次执行 vs 编辑任务**：

| 场景 | API 和 prompt 来源 |
|------|-------------------|
| **首次执行**（新建任务） | 模板 `pipeline.steps` 定义 |
| **编辑任务**（用户修改请求） | Agent 根据用户意图决定，可自定义 prompt |

**核心判断：是否需要图片编辑 API？**

```mermaid
flowchart TD
    A[用户指令] --> B{分析意图}
    B -->|涉及图片内容修改| C[路径 A: nano-banana-pro API]
    B -->|不涉及图片内容修改| D[路径 B: 直接修改参数]
    
    C --> C1[Agent 优化 prompt]
    C1 --> C2[可选: visual-analyzer 获取精确区域]
    C2 --> C3[调用编辑 API]
    C3 --> C4[编辑后判断参数变化]
    
    D --> D1[计算新参数值]
    D1 --> D2[调用 compose/text 步骤]
```

**判断表**：

| 用户意图 | 需要图片编辑? | 执行路径 |
|----------|---------------|----------|
| "帽子换成红色" | **是** | nano-banana-pro API |
| "加个蝴蝶结" | **是** | nano-banana-pro API |
| "把耳朵修圆一点" | **是** | nano-banana-pro API |
| "去掉那个斑点" | **是** | nano-banana-pro API |
| "大一点" | **否** | 直接改 scale |
| "往左移" | **否** | 直接改 anchor |
| "名字改成小花" | **否** | 直接改 text |
| "文字大一点" | **否** | 直接改 fontSize |

### 10.7 抠图阶段判断

**从模板获取抠图目标**：

```python
extraction_target = config["_agent_summary"]["extraction_target"]  # 如 "head"
subject_hint = config["template_meta"]["subject_hint"]  # 如 "宠物头像 尽量圆一点"
```

**判断标准**：

| 评分 | 标准 | 处理 |
|------|------|------|
| 8-10 | 形状圆润、边缘自然、只有目标部位 | 继续 |
| 5-7 | 有小问题但可接受 | 尝试优化 |
| 1-4 | 形状突兀、有残留、包含不该有的部分 | **必须回退** |

**典型问题与回退方案**：

| 问题 | 回退方案 |
|------|----------|
| 耳朵太尖，与圆形不协调 | 用 image-generator 编辑让头部更圆润 |
| 包含身体 | 调整 prompt 重新编辑，只保留头部 |
| 边缘锯齿 | 换 birefnet 模型重新抠图 |
| 有背景残留 | 调高 threshold 重新抠图 |

### 10.8 合成阶段判断

**关键概念区分**（必须理解）：

| 概念 | 含义 | 用途 |
|------|------|------|
| `anchor` | 主体放到画布**哪个位置** | **执行合成时使用** |
| `target_center` | 参考图中主体的位置（验证用） | **仅用于检查**，不用于设置参数 |

**严重错误示例**：

```
❌ 看到 checkpoint 返回 target_center: (79%, 73%)
   就把 anchor 改成 (0.79, 0.73)
   结果：主体跑到右下角被裁切
   
✅ 正确：使用模板定义的 anchor: [0.5, 0.5]
```

**Agent 合成参数决策流程**：

```
1. 读取模板参考值
   → layout.subjects[].scale（如 0.62）
   → layout.subjects[].anchor（如 [0.5, 0.5]）
   
2. 运行 --analyze 分析输入图片
   → 获取 recommended_scale、shape_type
   
3. 根据模板参考值 + 图片分析决定最终参数
   → 主体形状正常（square）→ 使用模板参考值
   → 主体形状特殊（tall/wide）→ 基于模板参考值调整
   → 发现问题 → 在模板参考值基础上微调
```

**关键：Agent 先读取模板参考值，再根据图片分析调整，不是凭空决定**

**合成后检查清单**：

| 检查项 | 合格 | 不合格 |
|--------|------|--------|
| 主体位置 | 居中，是视觉焦点 | 偏移，不是焦点 |
| 主体大小 | 占粉色区域 50-60% | 太大被裁切/太小看不清 |
| 无遮挡 | 宠物完全可见 | 被文字/边框遮挡 |
| 在安全区内 | 不超出边框 | 超出被裁切 |

### 10.9 强制视觉检查（最重要）

每步执行后，Agent **必须**使用 Read 工具读取输出图片进行视觉检查：

```
执行步骤 → 返回 output 路径 → Agent 用 Read 读取图片 → 视觉检查 → 决策
```

**禁止行为**：

- ❌ 只看返回的 JSON 就继续下一步
- ❌ 不读取图片就说"看起来不错"
- ❌ 跳过视觉检查直接执行下一步

**正确做法**：

- ✅ 收到 output 路径后，立即用 Read 工具读取图片
- ✅ 观察图片后，给出具体的检查结论
- ✅ 基于实际看到的图片内容做决策

### 10.10 检查点定量验证

**合成后定量检查**：

| 检查项 | 目标值 | 容差 |
|--------|--------|------|
| 主体中心位置 | (79%, 73%) | ±5% |
| 主体面积占比 | 25.85% | ±3% |

**超出容差 = 必须回退调整**

**检查点输出格式示例**：

```
【强制检查点 - after_composition】

1. 图片对比:
   - 当前输出已读取: 是
   - 参考图已读取: 是

2. 定量检查:
   - 主体中心位置: 约 78%, 71% (目标: 79%, 73%, 容差: ±5%) → 通过
   - 主体面积占比: 约 24% (目标: 25.85%, 容差: ±3%) → 通过

3. 质量检查:
   - 主体是否被遮挡: 否 → 通过
   - 主体是否被裁切: 否 → 通过
   - 主体是否是焦点: 是 → 通过
   - 与参考图整体风格: 一致 → 通过

4. 判断结论: 通过
   → 继续 --step text
```

### 10.11 业务目标导向的美学判断

**核心原则**：先理解模板的业务目标，再用业务目标指导美学判断。不好看就回退，绝不凑合！

**判断前必须读取模板信息**：

```
从模板 config.json 获取：
- template_meta.target_product → 做什么产品？（如：地毯）
- template_meta.product_type   → 产品类型
- template_meta.subject_type   → 主体类型（如：pet 宠物）
- template_meta.subject_hint   → 主体要求提示
- _agent_summary.extraction_target → 抠什么？（如：head 头部）
```

**示例：宠物定制地毯的美学标准**：

```
业务目标：突出定制的宠物，让用户看到自己宠物的可爱形象
    ↓
美学标准：
1. 宠物主体必须是视觉焦点
2. 宠物不能被任何元素遮挡
3. 宠物头部要完整显示
4. 宠物大小要适中，不能太小（失去定制感）也不能太大（被裁切）
5. 文字不能压住宠物
6. 整体效果要"可爱"、"清新"，符合产品调性
```

**美学判断清单**：

| 检查项 | 判断标准 | 不合格后果 |
|--------|----------|------------|
| **主体突出** | 宠物是否是视觉中心？ | 回退调整位置/大小 |
| **无遮挡** | 宠物是否被文字/边框/装饰遮挡？ | 回退调整图层/位置 |
| **完整显示** | 宠物头部是否完整在画面内？ | 回退调整 scale/anchor |
| **大小适中** | 不太大（被裁切）不太小（看不清） | 回退调整 scale |
| **形状协调** | 与模板设计风格匹配（圆形→圆润） | 回退重新抠图编辑 |
| **边缘自然** | 无锯齿、无残留 | 回退重新抠图 |
| **整体协调** | 与参考图风格一致 | 回退到问题步骤 |

### 10.12 重试安全保护

**重试限制**：

- 单步骤最大重试: 3 次
- 整个任务最大重试: 5 次
- 同一问题相同方案: 最多 1 次（必须换方案）

**升级策略**：

```
第 1 次重试: 调整参数（threshold、edge_refinement）
第 2 次重试: 升级模型（rembg → birefnet）
第 3 次重试: 换备选方案（subject-extraction → image-generator）
```

**熔断条件**（触发后停止重试，报告问题）：

- 达到最大重试次数
- API 连续失败 3 次
- 预算超出限制
- 检测到死循环

### 10.13 异常情况处理

Agent 检测到异常时的决策调整：

| Agent 检测项 | 决策调整 |
|--------------|----------|
| 图片已透明背景 | → 跳过抠图 |
| 分辨率极高(>4K) | → 先降采样 |
| 主体过小/过大 | → 调整缩放 |
| 背景与主体难区分 | → 升级模型 |
| 编辑 API 输出 | → 必须重新去背景 |

---

## 十一、规则文件索引

| 文件 | 优先级 | 内容 |
|------|--------|------|
| `00-core-rules.mdc` | 最高 | 核心强制规则、检查点机制、美学判断 |
| `01-agent-workflow.mdc` | 高 | Agent 工作流、Skill 路由、决策流程 |
| `02-api-operations.mdc` | 中 | API 调用规范、可用模型、标准流程 |
| `03-technical.mdc` | 中 | 技术规范、编码标准、脚本规则 |

---

## 十二、典型工作流

```mermaid
flowchart TD
    A[用户上传图片] --> B[模板识别]
    B --> C[读取模板配置]
    C --> D[图片分析]
    D --> E{执行 pipeline.steps}
    E --> F[抠图/编辑]
    F --> G[检查点验证]
    G -->|通过| H[图层合成]
    G -->|失败| F
    H --> I[检查点验证]
    I -->|通过| J[文字渲染]
    I -->|失败| H
    J --> K[检查点验证]
    K -->|通过| L[最终输出]
    K -->|失败| J
    L --> M[版本记录]
```

---

## 十三、禁止行为总结

### 13.1 工作流禁止行为

1. **不跳过模板识别** - 必须先执行 `--step resolve-template`
2. **不跳过读取模板** - 识别后必须读取 `templates/{id}/config.json`
3. **不跳过看参考图** - 每步都必须对比参考图
4. **不盲用默认参数** - 必须读取模板参考值，再根据图片分析调整
5. **不一次执行到底** - 必须分步执行，每步检查
6. **不写死步骤顺序** - 步骤由模板 `pipeline.steps` 定义
7. **不凭空设参数** - scale/anchor 必须基于模板参考值 + 当前图片分析
8. **不随意执行完整流程** - 优先增量更新
9. **不混淆编辑和新增** - 编辑定位现有图层，新增创建新图层
10. **不绕过 orchestrate.py 调用底层 skill** - 必须使用 `--step` 参数
11. **不自己决定用什么 API** - API 由模板 `pipeline.steps[].api` 定义
12. **不自己写 prompt** - prompt 由模板 `pipeline.steps[].params.prompt` 定义
13. **不跳过模板定义的步骤** - 必须按 `pipeline.steps` 顺序执行

### 13.2 技术禁止行为

1. **不使用相对路径** - 必须使用绝对路径
2. **不在命令行直接传中文** - 必须使用 Base64 编码或配置文件
3. **不自己创建配置文件** - 配置必须由 orchestrate.py 生成
4. **不使用 PowerShell && 操作符** - 使用分号或分开执行
5. **不使用内联 Python 代码** - 禁止 `python -c "..."`
6. **不创建临时脚本** - 所有功能必须封装在 skill 脚本中

### 13.3 API 禁止行为

1. **不自己写脚本编辑图片** - 必须调用已定义的 API/Skill
2. **不在编辑 API prompt 中写 "transparent background"** - API 不支持透明输出
3. **不使用已失效的 851-labs/background-remover** - 已下线
4. **不跳过环境变量设置** - 必须设置 REPLICATE_API_TOKEN

### 13.4 检查点禁止行为

| 禁止行为 | 正确做法 |
|----------|----------|
| ❌ 不读输出图片就说"看起来不错" | ✅ Read 工具读取后描述具体内容 |
| ❌ 不读参考图就说"符合预期" | ✅ Read 工具读取参考图后对比 |
| ❌ 用"差不多""还行"敷衍 | ✅ 按格式输出具体检查结果 |
| ❌ 发现问题仍继续下一步 | ✅ 触发回退条件必须回退 |
| ❌ 跳过检查点直接执行 | ✅ 每个 checkpoint 都必须执行 |
| ❌ 凭感觉判断位置大小 | ✅ 对比定量标准和容差 |
| ❌ 根据 target_center 修改 anchor | ✅ 使用模板定义的 anchor |

---

## 十四、快速检查清单

Agent 执行任务时的自检清单：

```
□ 读取模板业务目标了吗？
□ 每一步都执行了 checkpoint 检查吗？
□ checkpoint 返回时：
    □ 用 Read 工具读取了输出图片吗？
    □ 用 Read 工具读取了参考图吗？
    □ 按 must_check 逐项检查了吗？
    □ 按 required_output_format 输出了判断吗？
    □ 有没有使用禁止的敷衍词（差不多/还行/基本符合）？
□ 触发 must_rollback_if 条件时回退了吗？
□ 最终效果符合业务目标和参考图吗？
□ 操作结束调用 commit 了吗？
```

---

## 十五、短期优化方向

### 15.1 人像定制模板

**目标**：支持人像抠全身

**具体任务**：

1. 复制 `templates/fresh_blue_pink/` 为 `templates/portrait_simple/`
2. 修改 `config.json`：
   - `_agent_summary.extraction_target`: `"body"`
   - `pipeline.steps[1].params.prompt`: `"Remove background, keep the person with natural edges. Preserve clothing and accessories."`
3. 创建对应背景图 `backgrounds/bg_portrait.png`
4. 创建 `references/references.json`，定义人像检查点

**修改文件**：
- `templates/portrait_simple/config.json`
- `templates/portrait_simple/backgrounds/`
- `templates/portrait_simple/references/references.json`

**验收标准**：上传人像照片 → 输出完整人像合成图，边缘自然无残留

---

### 15.2 椭圆文字路径

**目标**：`text-layout` 支持椭圆路径

**具体任务**：

1. 修改 `.cursor/skills/text-layout/scripts/path_text.py`
2. 新增 `pathType: "ellipse"` 支持
3. 新增参数：
   - `radiusX_percent`: 椭圆 X 轴半径百分比
   - `radiusY_percent`: 椭圆 Y 轴半径百分比
4. 计算公式：
   ```python
   x = centerX + radiusX * cos(angle)
   y = centerY + radiusY * sin(angle)
   ```

**修改文件**：
- `.cursor/skills/text-layout/scripts/path_text.py`（约 +50 行）

**验收标准**：配置 `"pathType": "ellipse", "radiusX_percent": 0.4, "radiusY_percent": 0.3` 后，文字沿椭圆排列

---

### 15.3 双主体自动布局

**目标**：双主体时自动计算 scale 和 anchor

**具体任务**：

1. 修改 `.cursor/skills/layer-composition/scripts/compose.py`
2. 新增 `--auto-layout` 参数
3. 双主体自动布局规则：
   ```python
   if subject_count == 2:
       subjects[0]: anchor=[0.35, 0.5], scale=0.28
       subjects[1]: anchor=[0.65, 0.5], scale=0.28
   ```
4. 根据主体宽高比自动微调 scale

**修改文件**：
- `.cursor/skills/layer-composition/scripts/compose.py`（约 +80 行）

**验收标准**：`--auto-layout --subjects a.png b.png` 自动居中对称排列，无需手动指定 anchor/scale

---

### 15.4 抠图质量自动检测

**目标**：抠图后自动检测边缘质量，返回评分

**具体任务**：

1. 新建 `lib/utils/edge_quality.py`
2. 实现检测函数：
   ```python
   def analyze_edge_quality(image_path: str) -> dict:
       """
       返回:
       {
           "edge_score": 85,        # 边缘质量评分 0-100
           "jagged_ratio": 0.02,    # 锯齿比例
           "residue_pixels": 120,   # 背景残留像素数
           "alpha_distribution": {...},  # 透明度分布
           "suggestion": null       # 低于 70 分时给出建议
       }
       """
   ```
3. 集成到 `orchestrate.py` 的 `step_extract` 返回值

**修改文件**：
- `lib/utils/edge_quality.py`（新建，约 150 行）
- `.cursor/skills/design-orchestrator/scripts/orchestrate.py`（约 +20 行）

**验收标准**：抠图后返回 `{"edge_score": 85, "suggestion": null}`，低于 70 分时自动建议 `"升级到 birefnet 模型"`

---

## 十六、文档版本信息

| 项目 | 信息 |
|------|------|
| 项目名称 | Auto Design v1.1 |
| 编排器版本 | v4.0（三层架构重构版）|
| 智能选择版本 | v4.2 |
| 文档更新日期 | 2026-02-09 |

---

## 附录 A：快速参考卡片

### 常用命令

```bash
# 模板识别
python orchestrate.py --step resolve-template --session-id <id> --template-hint "模板名"

# 执行 pipeline 步骤
python orchestrate.py --step pipeline-action --session-id <id> --action-id <step_id>

# 图层合成
python orchestrate.py --step compose --session-id <id> --scale 0.5 --anchor 0.5,0.5

# 文字渲染
python orchestrate.py --step text --session-id <id> --text-b64 <Base64>
```

### 模型费用速查

| 模型 | 费用 | 用途 |
|------|------|------|
| nano-banana | $0.02 | 快速编辑 |
| nano-banana-pro | $0.08 | 4K 输出 |
| flux-2-pro | $0.045 | 精确文字 |
| birefnet | $0.087 | 高精度抠图 |

### 检查点清单

```
□ 抠图后：边缘质量、背景残留、特征完整
□ 合成后：主体位置、大小、是否被遮挡
□ 文字后：文字清晰、不遮挡主体、整体协调
```

---

## 附录 B：故障排查

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| 模板识别失败 | 模板名称/别名不匹配 | 检查 `template_meta.aliases` |
| API 调用超时 | 网络问题或图片过大 | 重试或降低图片分辨率 |
| 中文乱码 | 未使用 Base64 编码 | 使用 `--text-b64` 参数 |
| 主体被裁切 | scale 过大 | 运行 `--analyze` 获取推荐值 |
| 抠图有残留 | 背景复杂 | 升级模型到 birefnet |
| 文字遮挡主体 | 布局参数不当 | 调整 anchor 或 scale |
