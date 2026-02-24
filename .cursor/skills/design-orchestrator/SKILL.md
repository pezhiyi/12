---
name: design-orchestrator
description: |
  设计编排器 v4.1：模板驱动 + Agent 决策。
  核心原则：先识别模板，再按模板 pipeline.steps 执行。
  流程：模板识别 → 读取配置 → 按 pipeline 执行 → 检查结果。
compatibility: Python 3.9+, replicate
metadata:
  layer: entry
  version: "4.1"
triggers:
  - 做一张图
  - 合成
  - 设计
  - 抠图
  - 大一点
  - 小一点
  - 往左
  - 往右
---

# Design Orchestrator v4.1

**核心原则：模板驱动，Agent 按 pipeline.steps 执行**

---

## 零、模板驱动流程（v4.1 核心）

```
Step 0: 模板识别
    python orchestrate.py --step resolve-template --session-id <id> --template-hint "用户输入"
              ↓
    返回: template_id, config_path, pipeline_steps[]
              ↓
Step 1: Agent 读取模板配置（强制）
    Read: templates/{template_id}/config.json
    重点查看: pipeline.steps[]
              ↓
Step 2+: 按 pipeline.steps 顺序执行
    python orchestrate.py --step pipeline-action --action-id <step_id>
              ↓
    每步检查输出，满意后继续
              ↓
Step N: 合成 + 文字
    python orchestrate.py --step compose ...
    python orchestrate.py --step text ...
```

**关键点：**
- 先识别模板，再按模板执行
- `pipeline.steps[]` 定义执行顺序和 API
- Agent 必须查看模板配置

---

## 零-A、快速命令参考（v4.1 新增）

```bash
# Step 0: 模板识别
python orchestrate.py --step resolve-template --session-id 31 --template-hint "清新粉蓝"

# Step 1+: 执行 pipeline 步骤（根据模板 pipeline.steps 依次执行）
python orchestrate.py --step pipeline-action --session-id 31 --template fresh_blue_pink --action-id subject_1_step_1 --input input/pet.png
python orchestrate.py --step pipeline-action --session-id 31 --template fresh_blue_pink --action-id subject_1_step_2
python orchestrate.py --step pipeline-action --session-id 31 --template fresh_blue_pink --action-id subject_1_step_3

# 合成
python orchestrate.py --step compose --session-id 31 --template fresh_blue_pink --scale 0.62 --anchor 0.5,0.5

# 文字（先创建 text_input.json，再执行）
python orchestrate.py --step text --session-id 31 --template fresh_blue_pink
```

**已废弃命令：**
```bash
# ⚠️ 以下命令已废弃，会显示警告
python orchestrate.py --step extract ...  # 使用 --step pipeline-action 代替
```

---

## 零-B、架构理念

```
Agent（决策者）
    │
    ├── 0. 识别模板 → resolve-template
    │
    ├── 1. 读取模板配置 → 了解 pipeline.steps
    │
    ├── 2. 按 pipeline.steps 顺序执行 → pipeline-action
    │       └── 每步的 API 由模板定义
    │
    ├── 3. 执行合成/文字
    │
    └── 4. 检查结果 → 不满意则调整重试
```

**关键点：**
- 执行顺序和 API 由模板 `pipeline.steps` 定义
- Agent 必须先查看模板，再执行
- 不再硬编码执行流程

---

## 一、业务目标导向（最重要）

### 不同模板 = 不同业务目标 = 不同决策

| 模板类型 | 业务目标 | 决策方向 |
|---------|---------|---------|
| **宠物定制地毯** | 还原用户宠物原貌 | 保持宠物特征，只优化抠图质量 |
| **卡通头像** | 可爱风格化 | 可以适度美化、圆润化 |
| **艺术海报** | 艺术表现力 | 可以大幅风格化处理 |
| **证件照** | 真实还原 | 严格保持原貌 |

### 从模板读取业务目标

```python
# 从 config.json 读取
business_goal = {
    "target_product": config["template_meta"]["target_product"],  # 如 "地毯"
    "subject_type": config["template_meta"]["subject_type"],      # 如 "pet"  
    "subject_hint": config["template_meta"]["subject_hint"],      # 具体要求
    "design_style": config["template_meta"]["design_style"],      # 设计风格
    "extraction_target": config["_agent_summary"]["extraction_target"]  # 抠什么
}
```

---

## 二、正确理解模板要求

### 示例：fresh_blue_pink（宠物定制地毯）

**模板原文：**
```
subject_hint: "宠物图片 默认用宠物头像 尽量的圆一点 不要有明显毛躁的边缘和抠图不完全的残留"
```

**正确理解：**
| 要求 | 正确理解 | 错误理解 |
|-----|---------|---------|
| "尽量圆一点" | 边缘过渡自然柔和 | ❌ 把宠物改成圆形 |
| "不要毛躁边缘" | 抠图边缘干净 | ❌ 去掉毛发 |
| "宠物头像" | 保留宠物完整头部特征 | ❌ 可以修改头部形状 |

**核心：用户买的是"我家宠物的定制地毯"，不是"AI改造版宠物"**

---

## 三、辅助工具：visual-analyzer

### 何时使用

Agent 可以**选择性**调用 `visual-analyzer` 获取图片分析信息：

```bash
# 分析输入图片
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --image "path/to/pet.jpg" \
  --session-id "task-xxx"
```

### 返回信息（供 Agent 参考）

```json
{
  "head": {
    "location": "center",
    "size_percent": 35,
    "clarity": "clear",
    "boundary_with_body": "fuzzy"
  },
  "subject": {
    "type": "cat",
    "fur_type": "short",
    "fur_color": "tabby brown"
  },
  "background": {
    "complexity": "medium",
    "contrast_with_subject": "high"
  },
  "extraction_assessment": {
    "difficulty": "medium",
    "reasons": ["背景简单", "但头身边界不清晰"],
    "problem_areas": ["neck area"]
  }
}
```

### Agent 如何使用这些信息

| 图片分析结果 | Agent 判断 | 决策 |
|------------|-----------|------|
| 头身边界清晰 + 背景简单 | 容易抠 | 用 nano-banana，标准 prompt |
| 头身边界模糊 + 背景复杂 | 难抠 | 用 nano-banana-pro，定制 prompt |
| 头部清晰 + 背景简单 | 容易 | 可以用便宜模型 |
| 毛发蓬松 + 边缘复杂 | 边缘难处理 | 需要 Pro + 强调边缘处理 |

**重点：分析结果是参考，Agent 自己判断要用什么**

---

## 四、分步执行 + Agent 介入

### Step 1: ANALYZE（分析模板 + 图片）

```bash
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step analyze \
  --input "path/to/pet.jpg" \
  --template "fresh_blue_pink" \
  --session-id "task-xxx"
```

**输出内容：**

1. **模板业务目标**
```json
{
  "business_understanding": {
    "core_value": "还原用户自己的宠物",
    "what_to_preserve": ["宠物原始特征", "毛色", "表情"],
    "what_NOT_to_do": ["改变形状", "过度美化"]
  }
}
```

2. **图片分析结果**（调用 visual-analyzer）
```json
{
  "image_analysis": {
    "subject": {"type": "cat"},
    "head": {"clarity": "clear", "boundary": "fuzzy"},
    "background": {"complexity": "complex"},
    "extraction_difficulty": {"level": "hard", "reasons": [...]}
  }
}
```

3. **建议**（供 Agent 参考，不是强制）
```json
{
  "model_recommendation": {
    "edit_model": "nano-banana-pro",
    "reason": "图片分析：头身边界模糊，背景复杂"
  },
  "generated_prompt": {
    "text": "Extract the cat's head...",
    "customization_notes": {...}
  }
}
```

**Agent 决策点：**
- 查看图片分析结果
- 判断建议是否合理
- 决定用什么模型、什么 prompt
- 可以采纳建议，也可以自己调整

---

### Step 2: EXTRACT（Agent 决定后执行）

```bash
# Agent 根据分析结果决定模型和 prompt
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step extract \
  --session-id "task-xxx" \
  --model "nano-banana"  # 或 nano-banana-pro，Agent 决定
  --prompt-b64 "<Agent 决定的 prompt>"
```

**Agent 如何决定 Prompt（基于图片分析）：**

| 图片特征 | Prompt 调整 |
|---------|-----------|
| 头身边界清晰 | 标准 prompt 即可 |
| 头身边界模糊 | 加 "use AI semantic understanding to find chin line" |
| 背景与主体颜色接近 | 加 "background is similar color, use semantic separation" |
| 毛发蓬松 | 加 "preserve fluffy fur texture, natural edges" |
| 耳朵尖锐 | 加 "keep pointed ears exactly as they are" |

**Agent 如何决定模型（基于图片分析）：**

| 图片特征组合 | 推荐模型 | 理由 |
|------------|---------|------|
| 边界清晰 + 背景简单 | nano-banana | 简单任务，省钱 |
| 边界模糊 + 背景复杂 | nano-banana-pro | 需要更强的 AI 理解 |
| 毛发复杂 + 边缘要求高 | nano-banana-pro | 边缘处理能力更强 |
| 快速预览/测试 | nano-banana | 先试基础版 |

**Prompt 模板（基于模板业务目标）：**

| 模板业务目标 | Prompt 策略 |
|------------|-----------|
| 还原宠物原貌 | "Extract head, preserve all features exactly" |
| 卡通风格化 | "Extract head, make it cuter and rounder" |
| 艺术表现 | "Extract head, stylize artistically" |

---

### Step 3: COMPOSE（图层合成）

```bash
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step compose \
  --session-id "task-xxx" \
  --scale 0.62 \
  --anchor "0.5,0.5"
```

---

### Step 4: TEXT（文字渲染）

**【唯一方式 - text_input.json 文件】**

```bash
# Step 1: Agent 使用 Write 工具创建文字输入文件
# 路径: data/sessions/{session_id}/text_input.json

# Step 2: 调用 text 步骤
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step text \
  --session-id "task-xxx"
```

**text_input.json 格式**：
```json
{
  "content": "爱你崽崽"
}
```

**【强制规则】**

| 行为 | 是否允许 |
|------|---------|
| 创建 `text_input.json` 传递文字 | ✅ 必须 |
| Agent 自己创建 `text_config.json` | ❌ 禁止（由 orchestrate.py 生成） |
| 直接调用 `path_text.py` | ❌ 禁止（必须通过 orchestrate.py） |
| 命令行传递中文参数 | ❌ 禁止 |

**为什么只用文件方式**：
- PowerShell 编码问题无法可靠解决，文件方式 100% 避免乱码
- JSON 文件使用 UTF-8 编码，Agent 使用 Write 工具创建，完全绕过编码层
- 统一调用 text-layout skill，保证文字路径配置一致

**【不硬编码原则】**
- 所有文字配置从模板 `text.headers[]` 读取
- 字体大小根据实际图片尺寸自动缩放
- 字体名自动映射到字体文件路径
- 使用 `radius_percent` 而非像素值，保证不同尺寸图片的兼容性

**配置来源：**
```
模板 config.json → text.headers[0]
├── style.font_size → fontSize（按图片比例缩放）
├── style.font → fontFamily（自动映射路径）
├── style.color → color
├── path.type → pathType
├── path.radius_percent → radius
├── path.direction → direction
├── path.group_spacing → groupSpacing
├── path.char_spacing → charSpacing
├── path.auto_adjust → autoAdjust
└── text.repeat → repeat
```

---

## 五、强制检查点机制（v4.1 新增）

### 检查点概述

每个步骤执行后，编排器返回 `checkpoint` 字段，**Agent 必须执行**检查点定义的所有检查项。

```
执行步骤 → 返回 checkpoint → Agent 读取 + 对比参考图 → 输出判断 → 通过/回退
```

### 检查点配置来源

检查点配置从**模板的 references.json** 读取：

```
templates/{template_id}/references/references.json
└── checkpoint_config
    ├── after_extraction  # 抠图后检查点
    ├── after_composition # 合成后检查点
    └── after_text        # 文字后检查点（最终）
```

### 三个强制检查点

| 检查点 | 触发时机 | 核心检查 |
|-------|---------|---------|
| `after_extraction` | 抠图完成后 | 边缘质量、背景残留、特征完整 |
| `after_composition` | 合成完成后 | 主体位置、大小、是否被遮挡 |
| `after_text` | 文字渲染后 | 整体效果、文字是否遮挡主体 |

### checkpoint 返回结构

```json
{
  "checkpoint": {
    "name": "after_composition",
    "required": true,
    "description": "合成后检查：确保主体正确放置",
    
    "reference_image": "templates/.../references/single_example.png",
    
    "quantitative_check": {
      "target_center": {"x": 79, "y": 73},
      "target_area_ratio": 25.85,
      "tolerance": {"position_percent": 5, "area_ratio_percent": 3}
    },
    
    "must_check": ["主体是否被遮挡", "位置是否正确", "..."],
    "must_rollback_if": ["主体被遮挡", "位置偏差明显", "..."],
    "forbidden_conclusions": ["差不多", "还行", "基本符合"],
    
    "required_output_format": "【强制检查点】\n1. 参考图对比: ..."
  }
}
```

### Agent 必须执行的流程

```
┌─────────────────────────────────────────────────────────────┐
│  1. 读取当前步骤输出图片                         【强制】     │
│     → Read 工具读取 checkpoint.output                       │
├─────────────────────────────────────────────────────────────┤
│  2. 读取参考图                                  【强制】     │
│     → Read 工具读取 checkpoint.reference_image              │
├─────────────────────────────────────────────────────────────┤
│  3. 对比检查                                    【强制】     │
│     → 逐项检查 must_check 列表                              │
│     → 定量对比 quantitative_check（位置、大小容差）          │
├─────────────────────────────────────────────────────────────┤
│  4. 输出判断                                    【强制】     │
│     → 按 required_output_format 格式输出                    │
│     → 禁止使用 forbidden_conclusions 中的敷衍词              │
├─────────────────────────────────────────────────────────────┤
│  5. 通过/回退                                   【强制】     │
│     → 触发 must_rollback_if 中任一条件 → 必须回退           │
│     → 全部通过 → 继续下一步                                 │
└─────────────────────────────────────────────────────────────┘
```

### 禁止行为

| 禁止行为 | 正确做法 |
|---------|---------|
| ❌ 不读取输出图片就说"看起来不错" | ✅ 用 Read 工具读取图片 |
| ❌ 不读取参考图就说"符合预期" | ✅ 用 Read 工具读取参考图对比 |
| ❌ 用"差不多""还行"等敷衍结论 | ✅ 按格式输出具体检查结果 |
| ❌ 发现问题仍继续下一步 | ✅ 触发回退条件必须回退 |
| ❌ 跳过检查点直接执行 | ✅ 每个检查点都必须执行 |

### 示例：after_composition 检查点执行

```
【强制检查点 - after_composition】

1. 参考图对比:
   - 已读取参考图: 是
   - 主体位置对比: 居中 vs 参考图 (79%, 73%)
   - 主体大小对比: 合适 vs 参考图 25.85%

2. 定量检查:
   - 主体中心位置: 约 78%, 72% (目标: 79%, 73%, 容差: ±5%)
   - 主体面积占比: 约 24% (目标: 25.85%, 容差: ±3%)
   
3. 质量检查:
   - 主体是否被遮挡: 否
   - 主体是否被裁切: 否
   - 主体是否是焦点: 是

4. 判断结论: 通过
   → 继续 --step text
```

---

## 六、质量判断标准（基于模板目标）

**宠物定制地毯的质量标准：**

| 检查项 | 判断标准 | 来源 |
|-------|---------|------|
| 特征完整 | 耳朵、眼睛、鼻子、毛色都在 | 业务目标：还原宠物 |
| 边缘自然 | 无锯齿，毛发过渡柔和 | subject_hint |
| 无残留 | 背景干净 | subject_hint |
| 像原图 | 用户能认出是自己的宠物 | 核心价值 |

**不应该的判断：**
- ❌ "耳朵太尖" → 这是宠物本来的样子
- ❌ "形状不够圆" → 宠物本来就不是圆的
- ❌ "毛发太乱" → 这是宠物的特征

---

## 七、Agent 介入决策点

每一步 Agent 都应该：

1. **读取输出的 business_understanding**
2. **基于业务目标判断结果**
3. **决定是否需要调整**

### 判断示例

**看到抠图结果后：**

```
❌ 错误判断："耳朵太尖了，需要圆润化"
   → 这是改变宠物特征，违背业务目标

✅ 正确判断："边缘有锯齿，需要优化抠图质量"
   → 这是提升抠图质量，符合 subject_hint

✅ 正确判断："有背景残留，需要清理"
   → 这是提升抠图质量，符合 subject_hint

✅ 正确判断："宠物特征完整，边缘自然，可以继续"
   → 符合业务目标
```

---

## 八、核心原则

1. **模板定义业务目标** - 一切决策基于模板
2. **不硬编码优化** - 优化策略从模板读取
3. **保持原貌优先** - 除非模板明确要求修改
4. **边缘质量 ≠ 形状修改** - 区分清楚
5. **用户价值为中心** - 用户要的是什么？

---

## 九、模板配置建议

如果模板需要支持智能编排，建议在 config.json 添加：

```json
{
  "intelligent_orchestrator": {
    "business_goal": "还原用户宠物原貌",
    "preserve_features": true,
    "allow_shape_modification": false,
    "allow_stylization": false,
    "edge_strategy": "natural_smooth",
    "quality_focus": ["edge_quality", "background_removal"],
    "avoid": ["feature_removal", "shape_change", "over_beautification"]
  }
}
```

这样 Agent 可以直接读取，无需推断。

---

## 十、完整执行示例（Agent 视角）

```
【Agent 执行流程】

1. 用户请求：处理 pet.jpg，用 fresh_blue_pink 模板
   ↓
2. 调用 --step analyze 获取分析信息
   ↓
3. 查看返回的 image_analysis：
   - 头身边界：fuzzy（模糊）
   - 背景复杂度：complex
   - 抠图难度：hard
   ↓
4. Agent 判断：
   "这张图头身边界模糊，背景复杂，需要用更好的模型"
   → 决定用 nano-banana-pro
   → 定制 prompt 加入边界处理提示
   ↓
5. 执行 --step extract（用 Agent 决定的模型和 prompt）
   ↓
6. 查看抠图结果：
   "边缘自然，没有残留，宠物特征完整"
   → 继续下一步
   ↓
7. 执行 --step compose
   ↓
8. 查看合成结果，满意后执行 --step text
   ↓
9. 最终检查，记录版本
```

**命令示例：**

```bash
# 1. 分析（获取图片分析信息）
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step analyze \
  --input "pet.jpg" \
  --template "fresh_blue_pink" \
  --session-id "task-001"

# 2. Agent 查看分析结果后，决定用 pro 模型
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step extract \
  --session-id "task-001" \
  --model "nano-banana-pro"  # Agent 决定
  --prompt-b64 "<Agent 定制的 prompt>"

# 3. Agent 检查抠图结果后，执行合成
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step compose \
  --session-id "task-001" \
  --scale 0.62 \
  --anchor "0.5,0.5"

# 4. Agent 检查合成结果后，添加文字
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step text \
  --session-id "task-001" \
  --text-b64 "5bCP54yr5bS9"
```

---

## 十一、Agent 决策 vs 工具建议

| | 工具提供 | Agent 决定 |
|---|---------|-----------|
| **图片分析** | 头部位置、边界清晰度、背景复杂度 | - |
| **模型建议** | "建议用 nano-banana-pro" | 用什么模型 |
| **Prompt 建议** | "建议加边界处理提示" | 最终 prompt |
| **执行** | - | 执行命令 |
| **质量判断** | - | 结果好不好 |
| **重试决定** | - | 需不需要重试 |

**关键：工具提供数据和建议，Agent 做最终决策**

---

## 十二、编辑任务流程

### 编辑 vs 新建的区别

| 任务类型 | 特征 | 执行方式 |
|---------|-----|---------|
| **新建** | 有 input + template | 完整 pipeline |
| **编辑** | 有 session-id，无新 input | 增量更新 |

### 编辑前必做：加载上下文

```bash
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step get-edit-context \
  --session-id "task-xxx"
```

**返回内容：**

```json
{
  "session_id": "task-xxx",
  "template": "fresh_blue_pink",
  "current_version": "v004",
  "current_output": "output/final.png",
  "layers": {
    "subjects": [
      {"id": "subject_0", "source_file": "head_003.png", "scale": 0.65, "anchor": [0.5, 0.5]}
    ],
    "text_layers": [
      {"id": "text_0", "content": "小猫"}
    ]
  },
  "history": [
    {"version": "v003", "instruction": "...", "changes": {...}},
    {"version": "v004", "instruction": "...", "changes": {...}}
  ],
  "files": {
    "extraction": ["head_001.png", "head_002.png", "head_003.png"],
    "composition": ["compose_001.png", "compose_002.png"],
    "output": ["final.png"]
  }
}
```

### 判断修改意图 → 决定执行路径

| 用户意图 | 需要图片编辑? | 执行路径 |
|---------|-------------|---------|
| "帽子换成红色" | **是** | nano-banana-pro API |
| "加个蝴蝶结" | **是** | nano-banana-pro API |
| "大一点" | **否** | `--step compose --scale 0.70` |
| "往左移" | **否** | `--step compose --anchor 0.45,0.5` |
| "名字改成小花" | **否** | `--step text --text-b64 xxx` |

---

### 编辑决策四步流程（强制 Agent 介入）

> **⚠️ 强制规则：调用编辑 API 前，Agent 必须亲自执行以下四步决策，禁止跳过或自动化！**

```
┌─────────────────────────────────────────────────────────────┐
│  Step 1: 先读模板 → 了解业务目标                【Agent 必做】  │
│  ────────────────────────────────────────────────────────── │
│  • 读取 template_meta：target_product, subject_type         │
│  • 明确：这个产品是什么？（地毯/海报/头像/...）                  │
│  • Agent 输出：「模板业务目标：xxx」                           │
├─────────────────────────────────────────────────────────────┤
│  Step 2: 理解核心价值 → 什么不能动？            【Agent 必做】  │
│  ────────────────────────────────────────────────────────── │
│  • 思考：用户为什么买这个产品？                                 │
│  • 判断：什么特征是核心价值，必须保留？                          │
│  • Agent 输出：「核心价值：xxx，不能动：xxx」                    │
├─────────────────────────────────────────────────────────────┤
│  Step 3: 结合用户需求 → 用户具体要什么？        【Agent 必做】  │
│  ────────────────────────────────────────────────────────── │
│  • 精确理解：用户指的是哪个位置？要做什么调整？                   │
│  • 查看图片：定位具体修改区域                                   │
│  • Agent 输出：「用户需求：在 xxx 位置做 xxx 调整」              │
├─────────────────────────────────────────────────────────────┤
│  Step 4: 综合判断 → 生成安全的 Prompt           【Agent 必做】  │
│  ────────────────────────────────────────────────────────── │
│  • 原则：在保护核心价值的前提下，满足用户需求                     │
│  • 格式：精确描述修改范围 + 明确禁止项                          │
│  • Agent 输出：「Prompt：xxx. Do NOT xxx.」                   │
└─────────────────────────────────────────────────────────────┘
```

**Agent 必须输出的决策记录：**

```
【编辑决策 - 四步流程】

Step 1 - 业务目标：{从模板读取的 target_product}
Step 2 - 核心价值：{什么是不能动的}
Step 3 - 用户需求：{用户具体要改什么，在哪里}
Step 4 - 生成 Prompt：{最终 prompt，包含禁止项}

→ 执行编辑 API
```

**禁止行为：**
- ❌ 不读模板直接生成 prompt
- ❌ 不思考核心价值直接编辑
- ❌ 笼统理解需求（"让它更好看"）
- ❌ prompt 不包含禁止项

**不同模板类型的核心价值：**

| 模板类型 | 核心价值 | 不能动的 | 可以优化的 |
|---------|---------|---------|-----------|
| 宠物定制 | 还原用户的宠物 | 宠物整体形状、五官、毛色 | 边缘轮廓、背景残留 |
| 人像定制 | 还原用户的样貌 | 五官、表情、肤色、发型 | 边缘、光影、背景 |
| 艺术海报 | 视觉冲击力 | 设计风格、主题 | 细节元素、色调 |
| 产品展示 | 产品真实性 | 产品外观、颜色、材质 | 背景、光线、角度 |
| 卡通头像 | 可爱风格化 | 基本可辨识性 | 可以美化、圆润化 |

**Prompt 生成原则：**

```
保护核心价值 + 精确描述修改范围 + 明确禁止项

格式：
"[具体修改内容]. Do NOT [核心价值相关的禁止项]."
```

**示例对比：**

| 场景 | 用户需求 | ❌ 错误 Prompt | ✅ 正确 Prompt |
|-----|---------|--------------|---------------|
| 宠物地毯 | "下巴那修进去一点" | "make the bottom edge more rounded" (可能改变整体形状) | "Slightly blend in the small protruding fur tuft at the bottom chin area. Do NOT change the overall shape of the pet's head." |
| 宠物地毯 | "边缘毛躁" | "make edges smooth and round" (可能改变轮廓) | "Clean up the jagged edges while preserving the natural fur outline. Do NOT modify the pet's shape." |
| 人像定制 | "背景有杂物" | "remove background" (可能影响人物边缘) | "Remove the objects in the background area only. Do NOT alter the person's appearance or edges." |

**关键区别：**
- ❌ "make rounder / smoother" → 可能改变整体形状
- ✅ "blend in the small protruding part" → 只处理局部边缘
- ❌ 笼统描述 → 可能导致过度编辑
- ✅ 精确定位 + 禁止项 → 保护核心价值

---

### 路径 A：图片编辑（需要 API）

1. **优化 prompt**（基于意图 + 上下文）
2. **获取精确区域**（可选）

```bash
python .cursor/skills/visual-analyzer/scripts/analyze.py \
  --image output/final.png --session-id xxx
```

3. **调用 nano-banana-pro**

```bash
python .cursor/skills/image-generator/scripts/edit.py \
  --input output/final.png \
  --prompt "将帽子颜色改成红色，帽子位于图片上方中央..." \
  --model nano-banana-pro \
  --out-dir data/sessions/xxx/process/edit
```

**⚠️ nano-banana-pro 无法输出透明背景！**
- prompt 中**禁止**写 "transparent background" / "remove background" / "on transparent"
- 如果编辑后需要透明背景 → 必须再用 birefnet 抠图

4. **编辑后判断参数变化**

图片编辑后，主体位置/大小可能变化，需重新计算 scale/anchor。

### 路径 B：参数修改（不需要 API）

直接修改参数，重新合成：

```bash
# 调大小（从上下文读取当前 scale=0.65，用户说"大一点"，改为 0.70）
python orchestrate.py --step compose --session-id xxx --scale 0.70

# 调位置（从上下文读取当前 anchor=[0.5,0.5]，用户说"往左"，改为 [0.45,0.5]）
python orchestrate.py --step compose --session-id xxx --anchor 0.45,0.5

# 改文字
python orchestrate.py --step text --session-id xxx --text-b64 "新文字Base64"
```

### 编辑后记录版本

```bash
python .cursor/skills/order-history-manager/scripts/main.py \
  --session-id xxx \
  --action commit \
  --instruction "柯基大一点" \
  --status success \
  --output output/final.png \
  --changes '{"subjects[0].scale": {"from": 0.65, "to": 0.70}}'
```
