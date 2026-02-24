图像设计系统 - 正确架构方案
> 基于 Agent Skills 官方规范 和 Anthropic Skills 实现

---

一、Agent Skills 规范要点
1. Skill 目录结构（自包含）
skill-name/
├── SKILL.md          # 必需：技能定义文件
├── scripts/          # 可选：可执行脚本
├── references/       # 可选：参考文档
└── assets/           # 可选：静态资源
2. SKILL.md 格式
---
name: skill-name
description: What this skill does and when to use it.
compatibility: Requires python 3.9+   # 可选
metadata:                              # 可选
  author: your-org
  version: "1.0"
---

# Skill Name

[Agent 执行指令]

## Examples
## Guidelines
2.1 SKILL.md 推荐结构（参考 Gemini Image Generator）
一个高质量的 SKILL.md 应包含以下部分：

---
name: design-orchestrator
description: 编排完整图像设计工作流，协调项目内技能按图像状态与用户指令执行。
compatibility: Python 3.9+, PIL, Replicate API
metadata:
  author: your-org
  version: "1.0"
  tags: [image-design, orchestration, multi-pet]
---

# Design Orchestrator

编排图像设计工作流的入口技能。

## Workflow

1. **加载模板**：读取 `templates/{id}/config.json` 和参考图
2. **分析输入**：识别主体数量、类型，决定 mode
3. **执行 Pipeline**：按 `extraction → composition → text_layout` 顺序调用
4. **验证输出**：对比参考图，自动修复不合格结果
5. **返回结果**：输出 final.png 路径

## Defaults and Rules

**默认值**：
- 默认 mode: `single`（单主体）
- 默认 scale: 从模板 config 读取
- 默认 anchor: 从模板 config 读取

**规则**：
- 如果检测到 2 个主体，自动切换到 `double` mode
- 如果用户指定特殊需求，优先使用用户参数
- 如果抠图失败，降级为单主体模式
- 如果输出不符合验证规则，自动触发修复

## Allowed Values

| 参数 | 允许值 | 说明 |
|-----|-------|-----|
| mode | `single`, `double`, `triple` | 主体数量模式 |
| scale | 0.1 ~ 1.0 | 主体缩放比例（用户配置值） |
| anchor | [0.0~1.0, 0.0~1.0] | 锚点位置 [x, y] |
| template_id | `template01`, `template02`, ... | 模板 ID |

> **Scale 参数说明**（三个不同概念）：
> - `scale`（0.1~1.0）：用户配置的原始缩放值
> - `scale_constraint`（见 INTENT_MAPPING.md）：意图调整时的边界约束（0.1~0.6）
> - `scale_clamp`（见 layer-composition/SKILL.md）：面积归一化后的最终限制（0.65~1.0）

## Scripts

### 完整流程

```bash
python scripts/orchestrate.py \
  --session-id "001" \
  --template "template01" \
  --input input/pet_a.png input/pet_b.png
增量调整
python scripts/orchestrate.py \
  --session-id "001" \
  --instruction "柯基小一点" \
  --incremental
仅验证
python scripts/orchestrate.py \
  --session-id "001" \
  --validate-only
Examples
示例 1：新建双宠物设计

用户："帮我做一张柯基和猫的合照"

Agent：

检测到 2 张输入图 → mode: double
加载 template01 的 double 布局参数
执行完整 pipeline
命令：
python scripts/orchestrate.py \
  --session-id "002" \
  --template "template01" \
  --input input/corgi.png input/cat.png
示例 2：调整主体大小

用户："柯基小一点"

Agent：

解析意图：scale decrease, target: 柯基
查看模板参考图，确定目标比例
增量执行 composition 步骤
命令：
python scripts/orchestrate.py \
  --session-id "002" \
  --instruction "柯基小一点" \
  --incremental
示例 3：特殊需求

用户："比模板再大 10%"

Agent：

识别为特殊需求（有明确偏移量）
读取模板 scale，计算 scale × 1.1
命令：
python scripts/orchestrate.py \
  --session-id "002" \
  --params '{"subject_b": {"scale_multiplier": 1.1}}'
Notes
首次运行需安装依赖：pip install -r requirements.txt
需要设置环境变量：REPLICATE_API_TOKEN
输出文件位于：data/sessions/{session_id}/output/
参考文档：
布局参数：references/LAYOUT_PARAMS.md
意图映射：references/INTENT_MAPPING.md
模板配置：templates/{id}/config.json
Agent 介入点
本 Skill 需要 Agent 在以下时机介入：

| 介入点 | 触发条件 | Agent 操作 |

|-------|---------|-----------|

| 初始分析 | 新会话开始 | 查看参考图 → 分析输入 → 决定参数 |

| 最终验证 | Pipeline 完成 | 查看参考图 → 对比输出 → 通过/修复 |

| 用户调整 | 收到调整指令 | 查看参考图 → 解析意图 → 增量执行 |


### 3. 命名规则

- **目录名 = name 字段**（必须匹配）
- 只能用：小写字母、数字、连字符（`a-z`, `0-9`, `-`）
- 不能以连字符开头/结尾，不能连续连字符

### 4. 渐进式信息披露

- **Metadata**：~100 tokens（启动时加载）
- **Instructions**：< 5000 tokens（激活时加载）
- **Resources**：按需加载

---

## 二、架构设计原则

- **单层 Skills**：只有 `.cursor/skills/` 一个目录
- **Skill 自包含**：scripts/references/assets 在 skill 目录内
- **共享代码分离**：通用逻辑放 `lib/`，供 scripts 导入
- **配置驱动**：模板参数、验证规则、意图映射由配置文件定义
- **增量执行**：支持从特定步骤重跑
- **会话隔离**：每个任务独立会话目录

---

## 三、完整目录结构

project-root/

│

├── .cursor/

│   ├── rules/                         # Agent 行为规则

│   │   ├── workflow.mdc               # 工作流规范

│   │   ├── coding-standards.mdc       # 编码规范

│   │   └── git-policy.mdc             # Git 规范

│   │

│   └── skills/                        # ★ Skills 目录（Cursor 自动发现）

│       │

│       │   # ─────────────────────────────────────────────────────

│       │   # 入口层 Entry

│       │   # ─────────────────────────────────────────────────────

│       ├── design-orchestrator/

│       │   ├── SKILL.md

│       │   ├── scripts/

│       │   │   └── orchestrate.py

│       │   └── references/

│       │       └── INTENT_MAPPING.md

│       │

│       │   # ─────────────────────────────────────────────────────

│       │   # 能力层 Capability

│       │   # ─────────────────────────────────────────────────────

│       ├── subject-extraction/

│       │   ├── SKILL.md

│       │   └── scripts/

│       │       └── extract.py

│       │

│       ├── layer-composition/

│       │   ├── SKILL.md

│       │   ├── scripts/

│       │   │   └── compose.py

│       │   └── references/

│       │       └── LAYOUT_PARAMS.md

│       │

│       ├── text-layout/

│       │   ├── SKILL.md

│       │   ├── scripts/

│       │   │   └── render.py

│       │   └── references/

│       │       └── TEXT_PARAMS.md

│       │

│       ├── image-enhancement/

│       │   ├── SKILL.md

│       │   └── scripts/

│       │       └── enhance.py

│       │

│       │   # ─────────────────────────────────────────────────────

│       │   # 基础层 Foundation

│       │   # ─────────────────────────────────────────────────────

│       ├── session-manager/

│       │   ├── SKILL.md

│       │   ├── scripts/

│       │   │   └── manager.py

│       │   └── references/

│       │       └── STATE_SCHEMA.md

│       │

│       ├── template-loader/

│       │   ├── SKILL.md

│       │   └── scripts/

│       │       └── loader.py

│       │

│       │   # ─────────────────────────────────────────────────────

│       │   # 元层 Meta (Skill 开发工具)

│       │   # ─────────────────────────────────────────────────────

│       └── skill-creator/

│           ├── SKILL.md

│           ├── scripts/

│           │   ├── init_skill.py          # 初始化新 skill

│           │   └── package_skill.py       # 打包验证 skill

│           └── references/

│               ├── workflows.md           # 工作流设计模式

│               └── output-patterns.md     # 输出格式模式

│

├── lib/                               # 共享代码库（Python 包）

│   ├── init.py

│   ├── api/

│   │   ├── init.py

│   │   └── replicate_client.py        # API 客户端

│   ├── image/

│   │   ├── init.py

│   │   ├── layout.py                  # 布局算法

│   │   ├── visual_center.py           # 视觉中心

│   │   └── enhancement.py             # 图像增强

│   ├── text/

│   │   ├── init.py

│   │   ├── circle_renderer.py         # 圆形文字

│   │   └── font_manager.py            # 字体管理

│   └── utils/

│       ├── init.py

│       ├── logger.py

│       └── config.py

│

├── templates/                         # 模板资源

│   ├── _schema.json                   # 模板配置 Schema

│   ├── template01/

│   │   ├── config.json                # 模板配置

│   │   ├── backgrounds/

│   │   │   └── base.png

│   │   └── references/

│   │       └── *.png

│   └── fonts/

│       ├── fonts.json

│       └── *.ttf

│

├── data/                              # 运行时数据（.gitignore）

│   └── sessions/                      # 会话目录（完全隔离）

│       └── {session_id}/

│           ├── input/                 # 该会话的输入文件

│           │   ├── pet_a.png

│           │   └── pet_b.png

│           ├── output/                # 该会话的输出文件

│           │   ├── final.png

│           │   └── final_with_text.png

│           ├── process/               # 中间处理结果

│           │   ├── extraction/

│           │   │   ├── a_raw.png

│           │   │   └── b_raw.png

│           │   ├── composition/

│           │   │   └── composed.png

│           │   └── debug/

│           │       └── layout_overlay.png

│           ├── state.json             # 会话状态

│           └── edit_log.json          # 编辑历史

│

├── scripts/                           # CLI 入口

│   └── run.py

│

├── tests/                             # 测试

│   └── ...

│

├── .env.example

├── .gitignore

├── pyproject.toml                     # 项目配置（推荐替代 requirements.txt）

└── README.md


---

## 四、层级架构图

```mermaid
flowchart TB
    subgraph skills [.cursor/skills/]
        subgraph entry [入口层]
            E1[design-orchestrator]
        end
        
        subgraph capability [能力层]
            C1[subject-extraction]
            C2[layer-composition]
            C3[text-layout]
            C4[image-enhancement]
        end
        
        subgraph foundation [基础层]
            F1[session-manager]
            F2[template-loader]
        end
        
        subgraph meta [元层]
            M1[skill-creator]
        end
    end

    subgraph lib [lib/ 共享代码]
        L1[api/]
        L2[image/]
        L3[text/]
        L4[utils/]
    end

    entry --> capability
    capability --> foundation
    capability --> lib
    foundation --> lib
    meta -.-> entry
    meta -.-> capability
    meta -.-> foundation
---

五、执行流程
用户指令
orchestrate.py
意图解析
extraction
composition
text_layout
final.png
---

六、关键文件说明
Skills 脚本（.cursor/skills/*/scripts/）：

orchestrate.py - 主流程编排、意图解析、步骤调度
extract.py - 主体抠图（调用 API）
compose.py - 图层合成、布局计算
render.py - 文字排版渲染
manager.py - 会话状态管理
loader.py - 模板配置加载
init_skill.py - 初始化新 skill 目录结构
package_skill.py - 验证并打包 skill
共享库（lib/）：

lib/api/replicate_client.py - API 客户端封装
lib/image/layout.py - 多主体自动布局算法
lib/image/visual_center.py - 视觉中心计算
lib/text/circle_renderer.py - 圆形文字渲染引擎
lib/utils/logger.py - 日志系统
配置文件：

templates/{id}/config.json - 模板配置（参数默认值、验证规则、意图映射）
templates/_schema.json - 模板配置 JSON Schema
---

七、SKILL.md 模板示例
入口层 Skill
---
name: design-orchestrator
description: Orchestrate image design workflow. Parse user intent, coordinate skills, manage incremental updates. Use when user starts design or requests adjustments.
compatibility: Python 3.9+
metadata:
  layer: entry
  version: "1.0"
---

# Design Orchestrator

编排图像设计工作流，解析用户意图，协调各技能执行。

## 使用场景

- 用户开始新设计任务
- 用户请求调整（"大一点"、"往左移"、"改文字"）

## 执行

\`\`\`bash
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --session 001 --template template01 --instruction "宠物大一点"
\`\`\`

## 增量更新规则

| 指令类型 | 重跑步骤 | 跳过步骤 |
|---------|---------|---------|
| 位置/大小 | composition → | extraction |
| 文字修改 | text_layout → | extraction, composition |
| 重新抠图 | extraction → | - |

## 参考

- [意图映射规则](references/INTENT_MAPPING.md)
能力层 Skill
---
name: layer-composition
description: Compose extracted subjects onto template background. Handle multi-subject layout, scaling, anchoring. Use after extraction, before text layout.
compatibility: Python 3.9+, Pillow
metadata:
  layer: capability
  version: "1.0"
---

# Layer Composition

将抠图结果合成到模板背景上，支持多主体布局。

## 参数

| 参数 | 类型 | 说明 |
|-----|------|------|
| subjects | list | 主体图片路径列表 |
| background | str | 背景图片路径 |
| scales | list | 各主体缩放比例 |
| anchors | list | 各主体锚点位置 [x, y] |

## 执行

\`\`\`bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects matted_a.png matted_b.png \
  --background base.png \
  --scales 0.3 0.35 \
  --anchors 0.35,0.5 0.65,0.5
\`\`\`

## 参考

- [布局参数说明](references/LAYOUT_PARAMS.md)
元层 Skill (skill-creator)
---
name: skill-creator
description: Guide for creating effective skills. Use when creating a new skill or updating an existing skill that extends agent capabilities with specialized knowledge, workflows, or tool integrations.
metadata:
  layer: meta
  version: "1.0"
---

# Skill Creator

创建规范化 Skill 的指导工具。

## 核心原则

1. **简洁至上** - Context window 是公共资源，只添加 Agent 真正需要的信息
2. **适度自由** - 根据任务脆弱性匹配具体程度（高/中/低自由度）
3. **渐进披露** - Metadata ~100 tokens → SKILL.md <5k tokens → Resources 按需

## Skill 创建流程

1. **理解需求** - 收集具体使用示例
2. **规划内容** - 确定 scripts/references/assets
3. **初始化** - 运行 `init_skill.py`
4. **编写实现** - 实现资源文件和 SKILL.md
5. **打包验证** - 运行 `package_skill.py`
6. **迭代优化** - 基于实际使用反馈改进

## 脚本使用

初始化新 skill：
\`\`\`bash
python .cursor/skills/skill-creator/scripts/init_skill.py --path .cursor/skills/my-new-skill
\`\`\`

打包验证 skill：
\`\`\`bash
python .cursor/skills/skill-creator/scripts/package_skill.py .cursor/skills/my-new-skill
\`\`\`

## 参考

- [工作流设计模式](references/workflows.md)
- [输出格式模式](references/output-patterns.md)
---

八、模板配置结构
templates/template01/config.json：

{
  "id": "template01",
  "name": "清新粉蓝",
  "version": "1.0",
  
  "background": {
    "path": "backgrounds/base.png",
    "size": [1024, 1024]
  },
  
  "layouts": {
    "single": {
      "subject_a": { "scale": 0.45, "anchor": [0.5, 0.5] }
    },
    "double": {
      "subject_a": { "scale": 0.28, "anchor": [0.36, 0.5] },
      "subject_b": { "scale": 0.32, "anchor": [0.64, 0.5] }
    }
  },
  
  "text": {
    "enabled": true,
    "preset": "qingxin",
    "default_content": ["我爱你", "�ЮБЛЮ ТЕБЯ", "forever"]
  },
  
  "validation": {
    "subject_ratio": { "min": 0.15, "max": 0.6 },
    "overlap_threshold": 0.1
  },
  
  "intent_mapping": {
    "大一点": { "param": "scale", "delta": 0.05 },
    "小一点": { "param": "scale", "delta": -0.05 },
    "往左移": { "param": "anchor_x", "delta": -0.05 },
    "往右移": { "param": "anchor_x", "delta": 0.05 }
  }
}
---

九、Skill 创建规范（来自 anthropics/skills）
核心原则
1. 简洁至上
Context window 是公共资源。默认假设：Claude 已经很聪明，只添加它真正不知道的信息。

挑战每条信息："Claude 真的需要这个解释吗？"
优先用简洁示例，而非冗长说明
2. 适度自由
根据任务脆弱性匹配具体程度：

| 自由度 | 适用场景 | 形式 |

|-------|---------|------|

| 高 | 多种方法有效、依赖上下文 | 文本指令 |

| 中 | 有首选模式、允许变化 | 伪代码/参数化脚本 |

| 低 | 操作脆弱、一致性关键 | 具体脚本、少参数 |

3. 渐进披露
| 级别 | 内容 | 大小 | 加载时机 |

|-----|------|------|---------|

| 1 | name + description | ~100 tokens | 启动时 |

| 2 | SKILL.md body | <5000 tokens | 激活时 |

| 3 | scripts/references/assets | 无限制 | 按需 |

Skill 目录结构
skill-name/
├── SKILL.md                # 必需
├── scripts/                # 可执行代码（确定性、重复性任务）
│   └── *.py
├── references/             # 参考文档（按需加载）
│   └── *.md
└── assets/                 # 静态资源（用于输出，不加载到 context）
    └── *.png, *.ttf, ...
SKILL.md 编写指南
Frontmatter（必需）
---
name: skill-name              # 必需，与目录名匹配
description: |                # 必需，这是触发机制
  What this skill does.
  When to use it (trigger conditions).
---
description 是触发机制，必须包含：

技能功能描述
使用时机（触发条件）
Body（必需）
使用祈使句/动词不定式
SKILL.md 保持在 500 行以内
详细内容拆分到 references/
不要包含的文件
README.md
INSTALLATION_GUIDE.md
CHANGELOG.md
用户文档
Skill 只包含 Agent 执行任务所需的信息。

渐进披露模式
模式 1：高层指南 + 引用

# PDF Processing

## Quick start
[简短示例]

## Advanced features
- **Form filling**: See [FORMS.md](references/FORMS.md)
- **API reference**: See [REFERENCE.md](references/REFERENCE.md)
模式 2：按领域/变体组织

cloud-deploy/
├── SKILL.md (workflow + 选择指南)
└── references/
    ├── aws.md
    ├── gcp.md
    └── azure.md
用户选择 AWS 时，Claude 只读 aws.md。

创建流程
理解需求 - 收集具体使用示例，明确功能边界
规划内容 - 分析示例，确定 scripts/references/assets
初始化 - init_skill.py --path <path>
编写实现 - 实现资源，编写 SKILL.md
打包验证 - package_skill.py <skill-dir>
迭代优化 - 基于实际使用反馈改进
---

十、项目实战经验（来自测试日志）
1. 抠图流程问题与修复
问题现象（来自 TWO_PETS_LOVE_2_DIAGNOSIS.md）：

步骤3「再次去背景」对已抠好的透明图过度删除，主体只剩 0.79%
两只宠物抠图尺寸差异大（1184×1184 vs 599×599）
视觉面积归一化基于异常输入，导致比例失调
已实施的修复：

# 1. 抠图结果有效性校验（任一失败即中断）
validate_all_pet_mattings():
  - alpha 覆盖率：0.05 <= ratio <= 0.6（圆形：0.08~0.45）
  - 最大连通域占比 >= 80%
  - 长宽比：0.6 <= w/h <= 1.8（圆形：0.7~1.6）

# 2. 视觉面积归一化安全兜底
normalize_visual_areas():
  - factor_clamp: (0.75, 1.25)，圆形 (0.80, 1.20)
  - scale_clamp: (0.65, 1.0)，禁止 > 1.0

# 3. anchor 硬约束
- 通用：x ∈ [0.2, 0.8]，y ∈ [0.25, 0.75]
- 圆形双宠：x ∈ [0.30, 0.70]，y ∈ [0.42, 0.62]
待优化：

步骤3 的「再次去背景」应检测输入是否已是透明底图，避免误删主体
抠图输出应标准化尺寸，或按视觉面积而非像素尺寸计算 scale
增加「降级为单宠物」的自动回退机制
2. 参数调整与重叠问题
问题现象：

用户指令「柯基小一点」导致两只宠物重叠
自动增强步骤覆盖了用户手动参数
根因分析：

用户调整 scale → has_custom_layout = True
→ compose.py 不再计算自动 anchor
→ 默认 anchor (0.5, 0.5) → 两只重叠
已实施的修复：

# orchestrate.py 区分 custom scale 和 custom anchor
if only_scale_custom and not anchor_custom:
    anchors = None  # 让 compose.py 自动计算位置
    
# compose.py 支持 use_template_config 标志
if use_template_config:
    skip auto-adjustments  # 使用模板精确参数
待优化：

意图解析应更智能地理解「相对调整」vs「绝对设置」
模板配置应支持「锁定模式」，手动参数完全覆盖自动计算
3. 圆形模板专用处理
经验总结：

圆形模板需要更严格的 anchor 边界（宠物必须在粉色圆内）
组合中心应偏下（0.5, 0.53）以视觉平衡
需要全局缩放系数（0.85）防止溢出
双宠物需要内描边增强边缘
配置示例（已在 template01/config.json 实现）：

{
  "params": {
    "composition": {
      "double": {
        "subject_a": { "scale": 0.28, "anchor": [0.36, 0.50] },
        "subject_b": { "scale": 0.32, "anchor": [0.64, 0.50] },
        "global_scale": 1.0
      }
    }
  }
}
---

十一、优化提升方案
1. 代码组织优化
现有问题：

共享代码分散在 utils/、core/ 多处
导入路径复杂
改进方案：

统一使用 lib/ 作为共享代码库
按功能域划分子包：lib/api/、lib/image/、lib/text/
使用 pyproject.toml 配置项目，支持 pip install -e .
# 改进后的导入
from lib.api import ReplicateClient
from lib.image import calculate_layout, find_visual_center
from lib.text import CircleTextRenderer
2. 配置系统优化
现有问题：

参数硬编码在脚本中
模板配置结构不规范
改进方案：

定义 JSON Schema 验证模板配置
所有参数默认值在 config.json 中定义
支持配置继承（模板继承基础模板）
{
  "$schema": "../_schema.json",
  "extends": "base-template",
  "layouts": { ... }
}
3. 会话状态优化
现有问题：

state.json 结构不稳定
缺少版本控制和回滚能力
input/output 分散，难以管理
改进方案：

A. 会话完全隔离（核心原则）

每个会话拥有独立的 input、output、process 目录，实现完全隔离：

data/sessions/{session_id}/
│
├── input/                     # 该会话的输入
│   ├── pet_a.png
│   └── pet_b.png
│
├── output/                    # 该会话的输出
│   ├── final.png
│   ├── final_with_text.png
│   └── versions/              # 历史版本（每次修改后保存）
│       ├── v001_initial.png
│       ├── v002_scale_adjust.png
│       └── v003_position_fix.png
│
├── process/                   # 处理中间结果
│   ├── extraction/
│   ├── composition/
│   └── debug/
│
├── logs/                      # ★ 完整日志
│   ├── execution.log          # 执行日志（文本格式，便于阅读）
│   ├── execution.jsonl        # 结构化日志（JSON Lines，便于分析）
│   ├── api_calls.jsonl        # API 调用记录
│   └── errors.log             # 错误日志
│
├── meta.json                  # ★ 会话元数据
├── state.json                 # 当前状态
├── instructions.json          # ★ 用户指令完整记录
└── edit_log.json              # 编辑历史（参数变更）
会话文件详细说明
1. meta.json - 会话元数据

{
  "session_id": "00548",
  "created_at": "2026-02-04T10:00:00Z",
  "updated_at": "2026-02-04T11:30:00Z",
  "template_id": "template01",
  "template_version": "1.2",
  "status": "completed",  // pending | processing | completed | failed
  "total_iterations": 5,
  "total_api_calls": 12,
  "total_cost_estimate": 0.15,  // USD
  "tags": ["double", "corgi", "cat"],
  "user_satisfaction": null,  // 用户反馈评分
  "notes": "用户多次调整柯基大小"
}
2. instructions.json - 用户指令完整记录

记录每一次用户的原始指令，用于：

理解用户意图模式
训练意图解析
分析常见需求
{
  "instructions": [
    {
      "id": "inst_001",
      "timestamp": "2026-02-04T10:00:00Z",
      "raw_text": "帮我做一张双宠物的图",
      "parsed_intent": {
        "action": "create",
        "mode": "double",
        "confidence": 0.95
      },
      "result": "success",
      "output_version": "v001"
    },
    {
      "id": "inst_002",
      "timestamp": "2026-02-04T10:15:00Z",
      "raw_text": "柯基小一点",
      "parsed_intent": {
        "action": "scale",
        "target": "subject_b",
        "target_detection": "keyword_match",  // 如何识别目标
        "direction": "decrease",
        "magnitude": "small",
        "confidence": 0.85
      },
      "params_before": { "subject_b": { "scale": 0.32 } },
      "params_after": { "subject_b": { "scale": 0.27 } },
      "result": "success",
      "output_version": "v002",
      "user_feedback": null  // 用户是否满意
    },
    {
      "id": "inst_003",
      "timestamp": "2026-02-04T10:20:00Z",
      "raw_text": "再小一点，往左移",
      "parsed_intent": {
        "action": "compound",
        "operations": [
          { "action": "scale", "target": "subject_b", "direction": "decrease" },
          { "action": "move", "target": "subject_b", "direction": "left" }
        ],
        "confidence": 0.80
      },
      "result": "success",
      "output_version": "v003"
    }
  ],
  "statistics": {
    "total_instructions": 3,
    "success_count": 3,
    "failed_count": 0,
    "most_adjusted_subject": "subject_b",
    "most_common_action": "scale"
  }
}
3. logs/execution.jsonl - 结构化执行日志

每行一个 JSON 对象，便于日志分析：

{"ts":"2026-02-04T10:00:01Z","level":"INFO","step":"init","msg":"Session created","session_id":"00548"}
{"ts":"2026-02-04T10:00:02Z","level":"INFO","step":"load_template","msg":"Template loaded","template_id":"template01"}
{"ts":"2026-02-04T10:00:03Z","level":"INFO","step":"extraction","msg":"Starting extraction","subjects":2}
{"ts":"2026-02-04T10:00:15Z","level":"INFO","step":"extraction","msg":"API call","model":"851-labs/background-remover","input":"pet_a.png","duration_ms":5200}
{"ts":"2026-02-04T10:00:20Z","level":"WARN","step":"extraction","msg":"Alpha ratio low","subject":"a","ratio":0.12,"threshold":0.1}
{"ts":"2026-02-04T10:00:25Z","level":"INFO","step":"composition","msg":"Layout calculated","params":{"a":{"scale":0.28,"anchor":[0.36,0.5]},"b":{"scale":0.32,"anchor":[0.64,0.5]}}}
{"ts":"2026-02-04T10:00:30Z","level":"INFO","step":"composition","msg":"Composition complete","output":"process/composition/composed.png"}
{"ts":"2026-02-04T10:00:35Z","level":"INFO","step":"complete","msg":"Pipeline finished","total_duration_ms":34000}
4. logs/api_calls.jsonl - API 调用记录

详细记录每次 API 调用，用于成本分析和调试：

{"ts":"2026-02-04T10:00:15Z","api":"replicate","model":"851-labs/background-remover","input":{"image":"pet_a.png","steps":3},"output":"extraction/a_raw.png","duration_ms":5200,"status":"success"}
{"ts":"2026-02-04T10:00:22Z","api":"replicate","model":"851-labs/background-remover","input":{"image":"pet_b.png","steps":3},"output":"extraction/b_raw.png","duration_ms":4800,"status":"success"}
{"ts":"2026-02-04T10:01:00Z","api":"replicate","model":"nightmareai/real-esrgan","input":{"image":"composed.png","scale":2},"output":"enhanced.png","duration_ms":8500,"status":"success"}
5. edit_log.json - 参数变更记录

记录每次参数的具体变更，支持回滚：

{
  "edits": [
    {
      "id": "edit_001",
      "timestamp": "2026-02-04T10:00:00Z",
      "instruction_id": "inst_001",
      "action": "initial",
      "changes": {
        "mode": { "before": null, "after": "double" },
        "subject_a.scale": { "before": null, "after": 0.28 },
        "subject_b.scale": { "before": null, "after": 0.32 }
      },
      "snapshot_path": "output/versions/v001_initial.png"
    },
    {
      "id": "edit_002",
      "timestamp": "2026-02-04T10:15:00Z",
      "instruction_id": "inst_002",
      "action": "scale",
      "target": "subject_b",
      "changes": {
        "subject_b.scale": { "before": 0.32, "after": 0.27 }
      },
      "snapshot_path": "output/versions/v002_scale_adjust.png",
      "can_rollback": true
    }
  ],
  "current_version": "edit_002",
  "rollback_available": ["edit_001"]
}
好处：

方便归档和清理（删除会话目录即清理全部数据）
便于回溯和调试（所有相关文件在一处）
支持并行会话（不同会话互不干扰）
便于导出分享（打包整个会话目录）
智能化应用（基于完整记录）
完整的会话记录使系统能够实现以下智能功能：

1. 意图学习与预测

# 分析历史指令，学习用户偏好
def analyze_user_patterns(sessions_dir: Path):
    """分析所有会话的指令记录，提取模式"""
    patterns = {
        "common_instructions": Counter(),  # 常见指令
        "adjustment_sequences": [],         # 调整序列（如：大一点 → 再大一点）
        "target_preferences": Counter(),    # 目标偏好（用户更常调整哪个主体）
        "satisfaction_by_action": {}        # 各操作的满意度
    }
    
    for session in sessions_dir.iterdir():
        instructions = load_json(session / "instructions.json")
        for inst in instructions["instructions"]:
            patterns["common_instructions"][inst["raw_text"]] += 1
            if inst.get("user_feedback") == "satisfied":
                # 记录成功的参数组合
                pass
    
    return patterns

# 基于历史预测用户下一步操作
def predict_next_action(current_state, user_history):
    """根据当前状态和用户历史，预测可能的下一步"""
    # 如果用户经常在 "大一点" 后说 "再大一点"
    # 可以主动询问或提供快捷选项
    pass
2. 智能参数推荐

def recommend_parameters(template_id: str, subject_type: str):
    """基于历史成功案例推荐参数"""
    
    # 查找相似案例
    similar_sessions = find_sessions_by_template(template_id)
    successful_params = []
    
    for session in similar_sessions:
        instructions = load_json(session / "instructions.json")
        # 找到用户满意的最终参数
        if instructions.get("user_satisfaction", 0) >= 4:
            state = load_json(session / "state.json")
            successful_params.append(state["current"])
    
    # 计算推荐参数（取成功案例的中位数）
    if successful_params:
        return {
            "scale": median([p["scale"] for p in successful_params]),
            "anchor": median_anchor([p["anchor"] for p in successful_params])
        }
    
    return None  # 使用模板默认值
3. 问题诊断与自动修复

def diagnose_from_logs(session_id: str):
    """分析日志诊断问题"""
    logs = read_jsonl(f"sessions/{session_id}/logs/execution.jsonl")
    errors = read_file(f"sessions/{session_id}/logs/errors.log")
    
    diagnosis = []
    
    # 检查常见问题模式
    for log in logs:
        if log["level"] == "WARN" and "Alpha ratio low" in log["msg"]:
            diagnosis.append({
                "issue": "extraction_quality",
                "subject": log["subject"],
                "suggestion": "尝试跳过步骤3或使用其他抠图模型"
            })
        
        if log["level"] == "ERROR" and "timeout" in log["msg"].lower():
            diagnosis.append({
                "issue": "api_timeout",
                "api": log.get("api"),
                "suggestion": "重试或降低图片分辨率"
            })
    
    return diagnosis

# 基于历史错误自动选择修复策略
def auto_fix_based_on_history(error_type: str):
    """查找历史上相同错误的成功修复方案"""
    historical_fixes = query_error_fixes(error_type)
    if historical_fixes:
        # 选择成功率最高的修复方案
        best_fix = max(historical_fixes, key=lambda x: x["success_rate"])
        return best_fix["strategy"]
    return None
4. 成本分析与优化

def analyze_cost(session_id: str):
    """分析会话的 API 成本"""
    api_calls = read_jsonl(f"sessions/{session_id}/logs/api_calls.jsonl")
    
    cost_breakdown = {}
    for call in api_calls:
        model = call["model"]
        # 根据模型计算成本
        cost = estimate_cost(model, call["duration_ms"])
        cost_breakdown[model] = cost_breakdown.get(model, 0) + cost
    
    return {
        "total": sum(cost_breakdown.values()),
        "breakdown": cost_breakdown,
        "suggestions": generate_cost_suggestions(cost_breakdown)
    }

def generate_cost_suggestions(breakdown):
    """生成成本优化建议"""
    suggestions = []
    
    # 如果抠图调用次数过多
    if breakdown.get("extraction_calls", 0) > 3:
        suggestions.append("考虑缓存抠图结果，避免重复调用")
    
    # 如果增强调用成本高
    if breakdown.get("enhancement_cost", 0) > 0.1:
        suggestions.append("仅在最终输出时进行图像增强")
    
    return suggestions
5. 跨会话智能

class SessionIntelligence:
    """跨会话智能分析"""
    
    def get_template_best_practices(self, template_id: str):
        """获取模板的最佳实践（基于所有会话）"""
        sessions = self.find_sessions_by_template(template_id)
        
        # 统计最常用的参数组合
        param_combinations = Counter()
        for s in sessions:
            state = self.load_state(s)
            key = self._param_to_key(state["current"])
            param_combinations[key] += 1
        
        return param_combinations.most_common(5)
    
    def get_common_issues(self, template_id: str):
        """获取模板的常见问题"""
        issues = []
        for session in self.find_sessions_by_template(template_id):
            diagnosis = self.diagnose_from_logs(session)
            issues.extend(diagnosis)
        
        return Counter([i["issue"] for i in issues]).most_common()
    
    def suggest_improvements(self, template_id: str):
        """基于历史数据建议模板改进"""
        common_issues = self.get_common_issues(template_id)
        adjustments = self.get_common_adjustments(template_id)
        
        suggestions = []
        
        # 如果用户经常调整某个参数，说明默认值可能不合适
        for adj, count in adjustments:
            if count > 10:  # 超过10次相同调整
                suggestions.append(f"考虑调整默认{adj}，用户频繁进行相同调整")
        
        return suggestions
6. 会话回放与调试

def replay_session(session_id: str, to_version: str = None):
    """回放会话，重现任意历史状态"""
    edit_log = load_json(f"sessions/{session_id}/edit_log.json")
    
    for edit in edit_log["edits"]:
        print(f"[{edit['timestamp']}] {edit['action']}")
        print(f"  指令: {edit.get('instruction_id')}")
        print(f"  变更: {edit['changes']}")
        print(f"  快照: {edit['snapshot_path']}")
        
        if to_version and edit["id"] == to_version:
            break
    
    # 可以从快照恢复到任意历史状态
    if to_version:
        return load_image(edit_log["edits"][to_version]["snapshot_path"])
B. 会话创建流程

def create_session(session_id: str, input_files: list[str]) -> Path:
    """创建新会话，复制输入文件到会话目录"""
    session_dir = Path(f"data/sessions/{session_id}")
    
    # 创建目录结构
    (session_dir / "input").mkdir(parents=True)
    (session_dir / "output").mkdir()
    (session_dir / "process" / "extraction").mkdir(parents=True)
    (session_dir / "process" / "composition").mkdir()
    (session_dir / "process" / "debug").mkdir()
    
    # 复制输入文件
    for i, src in enumerate(input_files):
        suffix = chr(ord('a') + i)  # a, b, c...
        dst = session_dir / "input" / f"pet_{suffix}{Path(src).suffix}"
        shutil.copy(src, dst)
    
    # 初始化 state.json
    state = {
        "version": "1.0",
        "session_id": session_id,
        "created_at": datetime.now().isoformat(),
        "input_files": [f.name for f in (session_dir / "input").iterdir()],
        "current": {},
        "history": []
    }
    (session_dir / "state.json").write_text(json.dumps(state, indent=2))
    
    return session_dir
C. state.json Schema

定义 state.json Schema
每次修改生成快照，支持回滚
添加 edit_history 记录所有操作
{
  "version": "1.0",
  "session_id": "001",
  "created_at": "2026-02-04T10:00:00Z",
  "updated_at": "2026-02-04T10:30:00Z",
  "template_id": "template01",
  "input_files": ["pet_a.png", "pet_b.png"],
  "current": {
    "mode": "double",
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
    },
    { 
      "timestamp": "2026-02-04T10:30:00Z", 
      "action": "scale", 
      "instruction": "柯基小一点",
      "params": { "target": "b", "scale_delta": -0.05 },
      "snapshot_id": "snap_002" 
    }
  ]
}
4. 错误处理优化
现有问题：

错误信息不够明确
缺少自动恢复机制
改进方案：

定义错误代码体系
实现自动修复规则（配置驱动）
添加详细的调试日志
{
  "fix_rules": {
    "SUBJECT_TOO_SMALL": { "action": "scale", "params": { "delta": 0.1 } },
    "SUBJECT_OVERLAP": { "action": "adjust_anchor", "strategy": "spread" }
  }
}
4.1 API 结果存储策略（追加不替换）
核心原则：每次 API 调用的结果都独立存储，不覆盖之前的版本。

好处：

保留所有历史版本，便于回溯
避免意外丢失好的结果
支持"选择最佳版本"功能
便于对比不同参数的效果
失败时可回退到上一个成功版本
文件命名规则
{step}_{subject}_{timestamp}_{序号}.{ext}

示例：
extraction_a_20260204_103000_001.png  # 主体a的第1次抠图
extraction_a_20260204_103500_002.png  # 主体a的第2次抠图（重试）
composition_20260204_104000_001.png   # 第1次合成
composition_20260204_104500_002.png   # 调整后第2次合成
目录结构
data/sessions/{session_id}/
├── process/
│   ├── extraction/
│   │   ├── a/                              # 主体 a 的所有抠图版本
│   │   │   ├── 20260204_103000_001.png     # 版本1
│   │   │   ├── 20260204_103500_002.png     # 版本2（重试）
│   │   │   └── manifest.json               # 版本清单
│   │   └── b/
│   │       ├── 20260204_103100_001.png
│   │       └── manifest.json
│   │
│   ├── composition/
│   │   ├── 20260204_104000_001.png         # 合成版本1
│   │   ├── 20260204_104500_002.png         # 合成版本2
│   │   └── manifest.json
│   │
│   └── enhancement/
│       ├── 20260204_105000_001.png
│       └── manifest.json
│
├── output/
│   ├── versions/                           # 最终输出的所有版本
│   │   ├── v001_20260204_103000.png
│   │   ├── v002_20260204_104500.png
│   │   └── v003_20260204_110000.png
│   ├── final.png                           # 软链接或复制，指向当前最佳版本
│   └── manifest.json
│
└── state.json                              # 记录当前使用的版本
manifest.json 结构
每个步骤目录下的 manifest.json 记录所有版本：

{
  "step": "extraction",
  "subject": "a",
  "versions": [
    {
      "id": "001",
      "filename": "20260204_103000_001.png",
      "timestamp": "2026-02-04T10:30:00Z",
      "params": {
        "model": "851-labs/background-remover",
        "steps": 3
      },
      "api_call_id": "call_abc123",
      "duration_ms": 5200,
      "status": "success",
      "metrics": {
        "alpha_ratio": 0.35,
        "visual_area": 125000
      },
      "selected": false
    },
    {
      "id": "002",
      "filename": "20260204_103500_002.png",
      "timestamp": "2026-02-04T10:35:00Z",
      "params": {
        "model": "851-labs/background-remover",
        "steps": 2
      },
      "api_call_id": "call_def456",
      "duration_ms": 4800,
      "status": "success",
      "metrics": {
        "alpha_ratio": 0.42,
        "visual_area": 130000
      },
      "selected": true,
      "selected_reason": "alpha_ratio更高，主体更完整"
    }
  ],
  "current_version": "002",
  "total_api_calls": 2,
  "total_cost_estimate": 0.02
}
版本管理实现
# lib/version_manager.py

import json
from datetime import datetime
from pathlib import Path
import shutil

class VersionManager:
    """API 结果版本管理器 - 追加不替换"""
    
    def __init__(self, session_dir: Path):
        self.session_dir = session_dir
    
    def save_api_result(
        self, 
        step: str,                    # extraction, composition, enhancement
        result_data: bytes,           # 图片二进制数据
        params: dict,                 # API 调用参数
        api_call_id: str,             # API 调用 ID
        duration_ms: int,             # 耗时
        subject: str = None,          # 主体 ID（仅 extraction 需要）
        metrics: dict = None          # 结果指标
    ) -> dict:
        """
        保存 API 结果，返回版本信息
        不会覆盖任何已有文件
        """
        # 确定保存目录
        if subject:
            save_dir = self.session_dir / "process" / step / subject
        else:
            save_dir = self.session_dir / "process" / step
        save_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载或创建 manifest
        manifest_path = save_dir / "manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            manifest = {
                "step": step,
                "subject": subject,
                "versions": [],
                "current_version": None,
                "total_api_calls": 0,
                "total_cost_estimate": 0
            }
        
        # 生成新版本 ID
        version_id = f"{len(manifest['versions']) + 1:03d}"
        timestamp = datetime.now()
        timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
        
        # 保存文件（追加，不替换）
        filename = f"{timestamp_str}_{version_id}.png"
        file_path = save_dir / filename
        file_path.write_bytes(result_data)
        
        # 记录版本信息
        version_info = {
            "id": version_id,
            "filename": filename,
            "timestamp": timestamp.isoformat(),
            "params": params,
            "api_call_id": api_call_id,
            "duration_ms": duration_ms,
            "status": "success",
            "metrics": metrics or {},
            "selected": False
        }
        
        manifest["versions"].append(version_info)
        manifest["total_api_calls"] += 1
        
        # 保存 manifest
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        
        return version_info
    
    def select_version(
        self, 
        step: str, 
        version_id: str, 
        reason: str = None,
        subject: str = None
    ):
        """选择某个版本作为当前使用版本"""
        if subject:
            save_dir = self.session_dir / "process" / step / subject
        else:
            save_dir = self.session_dir / "process" / step
        
        manifest_path = save_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        
        # 更新选择状态
        for v in manifest["versions"]:
            if v["id"] == version_id:
                v["selected"] = True
                v["selected_reason"] = reason
                manifest["current_version"] = version_id
            else:
                v["selected"] = False
                v.pop("selected_reason", None)
        
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
    
    def get_current_version(self, step: str, subject: str = None) -> Path:
        """获取当前选择的版本文件路径"""
        if subject:
            save_dir = self.session_dir / "process" / step / subject
        else:
            save_dir = self.session_dir / "process" / step
        
        manifest_path = save_dir / "manifest.json"
        if not manifest_path.exists():
            return None
        
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        current_id = manifest.get("current_version")
        
        if not current_id:
            # 默认使用最新版本
            if manifest["versions"]:
                current_id = manifest["versions"][-1]["id"]
            else:
                return None
        
        for v in manifest["versions"]:
            if v["id"] == current_id:
                return save_dir / v["filename"]
        
        return None
    
    def get_all_versions(self, step: str, subject: str = None) -> list:
        """获取所有版本列表"""
        if subject:
            save_dir = self.session_dir / "process" / step / subject
        else:
            save_dir = self.session_dir / "process" / step
        
        manifest_path = save_dir / "manifest.json"
        if not manifest_path.exists():
            return []
        
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return manifest["versions"]
    
    def rollback_to_version(self, step: str, version_id: str, subject: str = None):
        """回滚到指定版本"""
        self.select_version(step, version_id, reason="用户手动回滚", subject=subject)
    
    def compare_versions(self, step: str, subject: str = None) -> dict:
        """对比所有版本的指标"""
        versions = self.get_all_versions(step, subject)
        
        comparison = {
            "best_by_metric": {},
            "versions": []
        }
        
        for v in versions:
            comparison["versions"].append({
                "id": v["id"],
                "timestamp": v["timestamp"],
                "metrics": v.get("metrics", {}),
                "selected": v.get("selected", False)
            })
            
            # 找出各指标的最佳版本
            for metric, value in v.get("metrics", {}).items():
                if metric not in comparison["best_by_metric"]:
                    comparison["best_by_metric"][metric] = {
                        "version_id": v["id"],
                        "value": value
                    }
                elif value > comparison["best_by_metric"][metric]["value"]:
                    comparison["best_by_metric"][metric] = {
                        "version_id": v["id"],
                        "value": value
                    }
        
        return comparison
使用示例
# 在抠图步骤中使用
vm = VersionManager(session_dir)

# 第1次抠图
result1 = call_matting_api(image, params1)
v1 = vm.save_api_result(
    step="extraction",
    subject="a",
    result_data=result1.content,
    params=params1,
    api_call_id=result1.call_id,
    duration_ms=result1.duration,
    metrics={"alpha_ratio": 0.35}
)

# 第2次抠图（调整参数重试）
result2 = call_matting_api(image, params2)
v2 = vm.save_api_result(
    step="extraction",
    subject="a",
    result_data=result2.content,
    params=params2,
    api_call_id=result2.call_id,
    duration_ms=result2.duration,
    metrics={"alpha_ratio": 0.42}
)

# 选择更好的版本
vm.select_version("extraction", "002", reason="alpha_ratio更高", subject="a")

# 获取当前版本用于下一步
current_image = vm.get_current_version("extraction", subject="a")

# 对比所有版本
comparison = vm.compare_versions("extraction", subject="a")
print(f"最佳 alpha_ratio 版本: {comparison['best_by_metric']['alpha_ratio']}")
5. 测试优化
改进方案：

为每个 Skill 添加单元测试
添加视觉回归测试（对比参考图）
使用 mock 避免 API 调用
tests/
├── skills/
│   ├── test_design_orchestrator.py
│   ├── test_layer_composition.py
│   └── ...
├── lib/
│   ├── test_layout.py
│   └── ...
└── fixtures/
    ├── images/
    └── configs/
6. 性能优化
改进方案：

图片处理使用懒加载
大图自动降采样处理，最后再放大
缓存抠图结果，避免重复调用 API
并行处理多主体抠图
# 并行抠图示例
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(extract_subject, images))
7. 抠图流程优化（基于项目经验）
现有问题：

步骤3「再次去背景」可能误删已抠好的主体
不同主体抠图尺寸差异导致布局失调
缺少智能降级机制
改进方案：

# 1. 智能跳过步骤3
def should_skip_step3(image):
    """检测是否已是透明底图"""
    alpha = np.array(image.split()[-1])
    background_ratio = np.sum(alpha == 0) / alpha.size
    return background_ratio > 0.5  # 已有足够透明区域

# 2. 标准化抠图输出
def standardize_matting_output(image, target_size=800):
    """标准化为固定尺寸，保持比例"""
    # 按视觉面积计算缩放，而非像素尺寸
    visual_area = calculate_visual_area(image)
    target_area = target_size * target_size * 0.4  # 目标占比40%
    scale = sqrt(target_area / visual_area)
    # ...

# 3. 抠图失败自动降级
def handle_matting_failure(pet_index, total_pets):
    if total_pets == 2:
        logger.warning(f"Pet {pet_index} matting failed, fallback to single")
        return "single"  # 降级为单宠物模式
8. 意图解析增强（基于项目经验）
现有问题：

中文指令编码问题（PowerShell）
复合指令解析不准确（"柯基小一点往左移"）
目标主体识别依赖简单关键词匹配
改进方案：

8.1 PowerShell 中文编码问题 - 永久配置方案
问题根源：PowerShell 默认编码不是 UTF-8，传递中文命令行参数时容易乱码。

永久配置步骤：

# 1. 打开 PowerShell Profile 文件
notepad $PROFILE

# 如果文件不存在，先创建：
if (!(Test-Path -Path $PROFILE)) {
    New-Item -ItemType File -Path $PROFILE -Force
}
notepad $PROFILE
在 Profile 文件中添加以下内容：

# === UTF-8 编码配置 ===
# 设置控制台输出编码为 UTF-8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# 设置 PowerShell 输出编码
$OutputEncoding = [System.Text.Encoding]::UTF8

# 设置 Python IO 编码
$env:PYTHONIOENCODING = "utf-8"

# 设置控制台代码页为 UTF-8 (65001)
chcp 65001 > $null

# 可选：设置 Python 默认编码
$env:PYTHONUTF8 = "1"
保存后重启 PowerShell 即可生效。

验证配置：

# 检查编码设置
[Console]::OutputEncoding
$OutputEncoding
chcp

# 测试中文输出
python -c "print('测试中文：柯基小一点')"

# 测试中文参数传递
python -c "import sys; print(sys.argv[1])" "柯基小一点"
Python 脚本入口配置（作为兜底）：

# 在所有入口脚本开头添加
import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
编码诊断脚本 scripts/check_encoding.py：

"""诊断当前环境的编码配置"""
import sys
import locale
import os

def diagnose():
    print("=== 编码诊断 ===")
    print(f"Python 版本: {sys.version}")
    print(f"平台: {sys.platform}")
    print(f"默认编码: {sys.getdefaultencoding()}")
    print(f"标准输出编码: {sys.stdout.encoding}")
    print(f"标准输入编码: {sys.stdin.encoding}")
    print(f"文件系统编码: {sys.getfilesystemencoding()}")
    print(f"区域设置: {locale.getpreferredencoding()}")
    print(f"PYTHONIOENCODING: {os.environ.get('PYTHONIOENCODING', '未设置')}")
    print(f"PYTHONUTF8: {os.environ.get('PYTHONUTF8', '未设置')}")
    
    # 测试中文
    test_str = "测试中文：柯基小一点"
    print(f"\n=== 中文测试 ===")
    print(f"测试字符串: {test_str}")
    
    # 诊断结果
    print("\n=== 诊断结果 ===")
    issues = []
    
    if sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        issues.append("标准输出编码不是 UTF-8")
    
    if sys.stdin.encoding.lower() not in ("utf-8", "utf8"):
        issues.append("标准输入编码不是 UTF-8")
    
    if not os.environ.get("PYTHONIOENCODING"):
        issues.append("PYTHONIOENCODING 环境变量未设置")
    
    if issues:
        print("⚠️ 发现以下问题：")
        for issue in issues:
            print(f"   - {issue}")
        print("\n请按照文档配置 PowerShell Profile")
    else:
        print("✓ 编码配置正常，中文指令应该可以正常传递")

if __name__ == "__main__":
    diagnose()
    
    # 如果有命令行参数，打印出来验证
    if len(sys.argv) > 1:
        print(f"\n=== 命令行参数测试 ===")
        for i, arg in enumerate(sys.argv[1:], 1):
            print(f"参数 {i}: {arg}")
8.2 复合指令分解
def parse_compound_instruction(instruction):
    """分解复合指令为多个原子操作"""
    operations = []
    # "柯基小一点往左移" → [scale(-0.1, target=柯基), move_left(target=柯基)]
    return operations
8.3 基于图片内容的主体识别（未来）
def identify_subject_by_image_analysis(subjects, instruction):
    """使用视觉模型识别目标主体"""
    # 调用 VLM 分析图片内容，匹配用户描述
9. 模板系统增强
改进方案：

{
  "layouts": {
    "double": {
      "lock_mode": "template",  // 新增：锁定模式
      "lock_options": {
        "template": "完全使用模板参数，忽略自动计算",
        "user": "完全使用用户参数",
        "hybrid": "用户参数覆盖模板参数，未指定的用模板"
      },
      "subject_a": { ... },
      "subject_b": { ... }
    }
  },
  
  "validation": {
    "enabled": true,
    "reference_image": "references/design_xxx.png",
    "tolerance": {
      "position": 30,  // px
      "scale": 0.1,
      "visual_similarity": 0.8  // 0-1
    }
  }
}
10. 执行流程可观测性
改进方案：

# 1. 结构化日志
logger.info({
    "step": "composition",
    "subjects": [
        {"id": "a", "scale": 0.28, "anchor": [0.36, 0.5], "visual_area": 12345},
        {"id": "b", "scale": 0.32, "anchor": [0.64, 0.5], "visual_area": 15678}
    ],
    "adjustments": ["normalize_visual_areas", "align_group_center"],
    "template_config_used": True
})

# 2. 中间结果保存
session/001/process/
├── step1_detection.json      # 检测结果
├── step2_extraction/
│   ├── a_raw.png             # 原始抠图
│   ├── a_validated.png       # 校验后
│   └── a_final.png           # 最终
├── step3_composition/
│   ├── layout.json           # 布局参数
│   ├── before_adjust.png     # 调整前
│   └── after_adjust.png      # 调整后
└── step4_text/
    └── final.png

# 3. 可视化调试
def save_debug_overlay(image, layouts, output_path):
    """在图片上绘制布局信息"""
    # 绘制 anchor 点、边界框、scale 值等
11. Agent 介入流程优化（核心）
问题：当前介入点缺乏明确的「看模板 → 调整参数 → 达到效果」路径，导致 Agent 操作随意性大。

核心原则：Agent 每次介入都必须先看模板参考图，以模板效果为目标进行调整。

介入流程图
Agent介入决策
否
是
是
否
1.加载模板参考图
介入触发
2.查看参考图
有特殊需求?
默认路径
特殊需求路径
目标:匹配模板效果
目标:模板+需求融合
计算参数差异
应用调整
对比结果与模板
达到效果?
完成
自动修复
三个介入点的详细路径
介入点 1：初始分析

触发：新任务开始
│
├─ 步骤 1: 加载模板
│   └─ 读取 templates/{id}/config.json
│   └─ 读取 templates/{id}/references/references.json
│
├─ 步骤 2: 查看参考图（必须）
│   └─ 打开 templates/{id}/references/*.png
│   └─ 识别参考图中的：主体数量、布局、比例、位置
│
├─ 步骤 3: 分析输入图
│   └─ 查看用户输入的原图
│   └─ 识别：主体类型、数量、当前状态
│
├─ 步骤 4: 参数决策
│   └─ 对比参考图与输入图
│   └─ 计算需要的：mode、scale、anchor
│   └─ 目标：让输出尽可能接近参考图效果
│
└─ 输出：写入 state.json 的初始参数
介入点 2：最终验证

触发：pipeline 执行完成
│
├─ 步骤 1: 加载参考图（必须）
│   └─ 读取 templates/{id}/references/*.png
│
├─ 步骤 2: 对比结果
│   └─ 查看 output/final.png
│   └─ 与参考图逐项对比：
│       ├─ 主体位置是否匹配？
│       ├─ 主体比例是否匹配？
│       ├─ 主体是否在安全区域内？
│       └─ 整体视觉效果是否接近？
│
├─ 步骤 3: 判定
│   └─ 通过 → 输出 final.png
│   └─ 不通过 → 进入自动修复
│
└─ 自动修复流程：
    ├─ 识别差异类型（位置偏移/比例失调/超出边界）
    ├─ 查阅 config.json 的 fix_rules
    ├─ 计算修正参数
    └─ 重跑 composition 步骤
介入点 3：用户调整

触发：用户发出调整指令
│
├─ 步骤 1: 加载当前状态
│   └─ 读取 session/{id}/state.json
│   └─ 读取当前输出图
│
├─ 步骤 2: 加载模板参考图（必须）
│   └─ 读取 templates/{id}/references/*.png
│   └─ 理解模板的「正确效果」是什么样
│
├─ 步骤 3: 解析用户意图
│   └─ 查阅 config.json 的 intent_mapping
│   └─ 判断：是否有特殊需求？
│       ├─ 无特殊需求：目标是「更接近模板」
│       └─ 有特殊需求：目标是「模板基础上的变化」
│
├─ 步骤 4: 计算调整参数
│   │
│   ├─ 【默认路径】无特殊需求
│   │   └─ 计算当前状态与模板的差异
│   │   └─ 生成「向模板靠近」的参数
│   │   └─ 示例："大一点" → 检查模板中比例，向模板比例靠近
│   │
│   └─ 【特殊需求路径】有明确需求
│       └─ 以模板为基准
│       └─ 叠加用户需求的偏移量
│       └─ 示例："比模板再大10%" → 模板scale × 1.1
│
├─ 步骤 5: 执行增量更新
│   └─ 只重跑受影响的步骤
│
└─ 步骤 6: 验证调整结果
    └─ 查看新输出
    └─ 确认是否达到预期（模板效果 或 模板+需求效果）
Agent 必须查看的资源
| 介入点 | 必须查看 | 可选查看 |

|--------|---------|---------|

| 初始分析 | 参考图、输入图 | config.json |

| 最终验证 | 参考图、输出图 | state.json |

| 用户调整 | 参考图、当前输出图、state.json | intent_mapping |

「看模板」的具体操作
# Agent 介入时的标准操作序列
def agent_intervention(intervention_type, session_id, template_id):
    """Agent 介入标准流程"""
    
    # 1. 必须：加载模板参考图
    references = load_references(f"templates/{template_id}/references/")
    
    # 2. 必须：查看参考图（Agent 视觉分析）
    for ref in references:
        analyze_reference_image(ref)  # Agent 查看并理解
        # 提取：主体位置、比例、布局特征
    
    # 3. 加载模板配置
    config = load_config(f"templates/{template_id}/config.json")
    template_params = config["layouts"][get_current_mode()]
    
    # 4. 根据介入类型执行不同路径
    if intervention_type == "initial":
        return initial_analysis(references, config)
    elif intervention_type == "validation":
        return final_validation(references, config, session_id)
    elif intervention_type == "adjustment":
        return user_adjustment(references, config, session_id)

def user_adjustment(references, config, session_id):
    """用户调整介入"""
    
    # 获取当前状态
    state = load_state(session_id)
    current_output = load_image(state["output_path"])
    
    # 解析用户意图
    instruction = state["pending_instruction"]
    intent = parse_intent(instruction, config["intent_mapping"])
    
    # 判断路径
    if intent.is_special_request:
        # 特殊需求路径：模板 + 用户需求
        base_params = config["layouts"][state["mode"]]
        adjusted_params = apply_user_offset(base_params, intent.offset)
    else:
        # 默认路径：向模板靠近
        target_params = config["layouts"][state["mode"]]
        current_params = state["current_params"]
        adjusted_params = move_towards_template(current_params, target_params, intent)
    
    return adjusted_params
特殊需求的判定
| 指令类型 | 判定 | 处理路径 |

|---------|------|---------|

| "大一点" | 相对调整，无特殊需求 | 向模板比例靠近 |

| "小一点" | 相对调整，无特殊需求 | 向模板比例靠近 |

| "往左移" | 相对调整，无特殊需求 | 向模板位置靠近 |

| "比模板大10%" | 有明确偏移需求 | 模板基础上 +10% |

| "不要按模板，我要XXX" | 有特殊需求 | 按用户指定参数 |

| "柯基要比猫大" | 有相对关系需求 | 模板基础上调整比例关系 |

更新 agent-skill-mode.mdc 的建议
## 核心介入点（优化版）

Agent 仅在以下 3 个点介入，**每次介入必须先查看模板参考图**：

| 介入点 | 触发 | 必须操作 | 目标 |
|--------|-----|---------|------|
| **介入点 1** | 新任务 | 看参考图 → 看输入图 → 计算参数 | 匹配模板效果 |
| **介入点 2** | 执行完成 | 看参考图 → 看输出图 → 对比验证 | 达到模板效果 |
| **介入点 3** | 用户指令 | 看参考图 → 解析意图 → 调整参数 | 模板效果 或 模板+需求 |

### 介入路径选择

用户指令 → 解析意图 → 有特殊需求？

│

├─ 否 → 【默认路径】以模板为目标

│       └─ 调整参数向模板靠近

│

└─ 是 → 【特殊路径】模板 + 需求

└─ 先匹配模板，再叠加需求偏移


### 禁止行为（新增）

- **不跳过看模板**：每次介入必须先查看参考图
- **不凭记忆调参**：参数必须基于模板配置计算
- **不忽略模板效果**：即使用户有需求，也要先理解模板目标
---

十三、快速启动清单
创建项目结构
mkdir -p .cursor/skills .cursor/rules lib templates data/sessions
初始化 Python 项目
# pyproject.toml
[project]
name = "image-design-system"
version = "1.0.0"
requires-python = ">=3.9"
dependencies = ["pillow", "replicate", "pydantic"]
创建入口 Skill
mkdir -p .cursor/skills/design-orchestrator/{scripts,references}
touch .cursor/skills/design-orchestrator/SKILL.md
配置环境变量
# .env
REPLICATE_API_TOKEN=your_token
创建第一个模板
mkdir -p templates/template01/{backgrounds,references}
touch templates/template01/config.json
---

十四、项目改进任务清单（优先级排序）
基于项目测试日志和实际运行问题，以下是按优先级排序的改进任务：

P0 - 必须修复（影响核心功能）
| ID | 任务 | 问题来源 | 预期效果 |

|----|------|---------|---------|

| P0-1 | 步骤3智能跳过 | 抠图主体被误删 | 检测已透明图片，跳过二次去背景 |

| P0-2 | 抠图失败自动降级 | 多宠物流程中断 | 失败时降级为单宠物，不中断流程 |

| P0-3 | 参数调整后保持布局 | 用户调整导致重叠 | 区分 scale/anchor 调整，智能保持布局 |

| P0-4 | Agent介入必须看模板 | 调参随意性大 | 强制先查看参考图，以模板为目标调整 |

| P0-5 | 更新agent-skill-mode规则 | 介入路径不明确 | 明确"看模板→调参数→达效果"路径 |

P1 - 重要优化（提升稳定性）
| ID | 任务 | 问题来源 | 预期效果 |

|----|------|---------|---------|

| P1-1 | 标准化抠图输出尺寸 | 尺寸差异导致比例失调 | 按视觉面积标准化，消除像素尺寸影响 |

| P1-2 | 复合指令分解 | 复杂指令解析不准 | 支持 "柯基小一点往左移" 等复合指令 |

| P1-3 | 模板锁定模式 | 自动计算覆盖手动参数 | 支持 template/user/hybrid 三种模式 |

| P1-4 | 结构化日志 | 问题难以追踪 | JSON格式日志，便于分析和调试 |

| P1-5 | PowerShell UTF-8永久配置 | 中文指令乱码 | 配置Profile实现永久UTF-8支持 |

| P1-6 | 编码诊断脚本 | 编码问题难排查 | check_encoding.py一键诊断 |

| P1-7 | API结果版本管理 | 覆盖导致丢失好结果 | 追加不替换，manifest记录所有版本 |

| P1-8 | 版本选择与回滚 | 无法回退到之前版本 | VersionManager支持选择和回滚 |

P2 - 体验优化（提升易用性）
| ID | 任务 | 问题来源 | 预期效果 |

|----|------|---------|---------|

| P2-1 | 中间结果保存 | 调试困难 | 每步保存处理结果，支持回溯 |

| P2-2 | 可视化调试叠加层 | 布局问题不直观 | 在图片上显示anchor/边界框/scale |

| P2-3 | 基于VLM的主体识别 | 关键词匹配不准 | 使用视觉模型识别"柯基""白猫"等 |

| P2-4 | 参考图自动对比 | 输出质量不确定 | 与参考图计算相似度，自动评分 |

P3 - 架构优化（长期维护）
| ID | 任务 | 问题来源 | 预期效果 |

|----|------|---------|---------|

| P3-1 | 共享代码迁移到lib/ | 导入路径混乱 | 统一代码组织，简化导入 |

| P3-2 | JSON Schema验证 | 配置错误难发现 | 启动时验证所有配置 |

| P3-3 | 单元测试覆盖 | 回归风险 | 核心函数100%覆盖 |

| P3-4 | 视觉回归测试 | UI变化难检测 | 自动对比输出图片差异 |

实施建议
Phase 1（1周）：P0-1, P0-2, P0-3

解决核心功能阻塞问题
确保多宠物流程稳定
Phase 2（2周）：P1-1, P1-2, P1-3, P1-4

提升系统稳定性
改善用户体验
Phase 3（持续）：P2-x, P3-x

根据实际使用反馈优先级调整
逐步完善架构
---

十五、已知问题与解决方案速查
| 问题现象 | 根因 | 解决方案 |

|---------|-----|---------|

| 抠图后主体几乎透明 | 步骤3对透明图再次去背景 | 检测alpha比例，跳过步骤3 |

| 两只宠物重叠 | 调整scale后anchor默认(0.5,0.5) | 仅调scale时保留自动anchor |

| 宠物比例失调 | 抠图尺寸差异+像素计算scale | 按视觉面积归一化 |

| 宠物超出圆形边界 | 通用anchor范围过大 | 圆形模板使用专用约束 |

| PowerShell中文乱码 | 默认编码非UTF-8 | 配置$PROFILE永久设置UTF-8（见8.1节） |

| 自动调整覆盖模板参数 | 增强步骤无条件执行 | use_template_config标志 |

| 组合中心偏移 | 异常输入影响中心计算 | anchor硬约束+clamp |

---

十六、参考资源
Agent Skills 规范：https://agentskills.io/specification
Anthropic Skills 实现：https://github.com/anthropics/skills
项目诊断文档：docs/TWO_PETS_LOVE_2_DIAGNOSIS.md
稳定性升级说明：docs/MULTI_PET_STABILITY_UPGRADE.md
多宠物工作流修复：docs/MULTI_PET_WORKFLOW_FIX.md