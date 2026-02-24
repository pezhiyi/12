# 模板结构规范文档

> 本文档定义了 auto_design 项目的模板配置规范，包含目录结构、配置文件格式、参数说明。

### 命名规范

- 所有 JSON 字段名使用 **snake_case**（如 `template_meta`、`safe_area`、`scale_range`）
- 与 Python 后端和 `_schema.json` 保持一致
- 完整参考实现见 `template_reference_example/config.json`（基础共享配置）及 `template_reference_example/variants/` 目录（按主体数量区分的变体配置）

---

## 目录结构

### 完整模板目录树

```
templates/
├── _schema.json                    # JSON Schema 验证规范
├── fonts/                          # 全局字体资源
│   ├── fonts.json                  # 字体配置映射
│   ├── msyh.ttc                    # 微软雅黑
│   ├── simhei.ttf                  # 黑体
│   ├── happy.ttf                   # 开心体
│   └── AaHuanLeBao-2.ttf          # 欢乐堡手写体
│
├── template_reference_example/      # 模板参考案例（完整示范）
│   ├── config.json                 # 【核心】基础共享配置
│   │
│   ├── variants/                   # 【重要】按主体数量区分的变体配置
│   │   ├── single.json            # 1 个主体的布局/抠图/文字配置
│   │   ├── double.json            # 2 个主体的布局/抠图/文字配置
│   │   └── triple.json            # 3 个主体的布局/抠图/文字配置
│   │
│   ├── backgrounds/                # 背景图层（所有变体共享）
│   │   ├── base.png               # 基础背景（必需）
│   │   ├── overlay.png            # 叠加层（可选）
│   │   └── variants/              # 背景变体
│   │       ├── light.png          # 浅色版本
│   │       └── dark.png           # 深色版本
│   │
│   ├── elements/                   # 装饰元素（所有变体共享）
│   │   ├── frames/                # 边框/相框
│   │   │   └── circle_frame.png   # 圆形边框
│   │   ├── decorations/           # 装饰物
│   │   │   ├── ribbon.png         # 丝带
│   │   │   └── stars.png          # 星星
│   │   ├── masks/                 # 蒙版
│   │   │   └── circle_mask.png    # 圆形蒙版
│   │   └── effects/               # 特效层
│   │       └── glow.png           # 发光效果
│   │
│   ├── text/                       # 文字预设（所有变体共享基础，variant 可覆盖）
│   │   └── presets.json           # 文字样式预设
│   │
│   └── references/                 # 参考图（每个变体一张）
│       ├── references.json        # 参考图索引 + Agent 检查指引
│       ├── single_example.png     # 单主体参考图
│       └── double_example.png     # 双主体示例
│
└── template02/                     # 另一个模板...
    └── ...
```

---

## 变体架构 (Variants)

> **核心理念**：同一个模板，不同主体数量有不同的布局、抠图策略和参数。共享设置放 `config.json`，差异化设置放 `variants/*.json`。

### 为什么需要变体？

| 场景 | 1 个宠物头 | 2 个宠物头 | 3 个宠物头 |
|------|-----------|-----------|-----------|
| 头部缩放 | 0.55（大而突出） | 0.38/0.40（适中） | 0.30/0.33（紧凑） |
| 位置 | 居中 [0.50, 0.48] | 左右错落 | 倒三角分布 |
| 文字圆环半径 | 350（标准） | 340（略收） | 330（再收） |
| 归一化 | 不需要 | 需要（平衡两个头大小） | 需要（三个头更严格） |
| 重叠允许度 | 无 | 12%（营造亲密感） | 10%（确保面部可辨） |

### 加载与合并机制

```
Agent 加载流程:
1. 读取 config.json → 获得画布、图层、文字、约束等共享设置
2. 根据用户上传图片数量 → 选择对应 variants/*.json
3. 合并 → variant 中的字段覆盖 base 中的同名字段
4. variant 未定义的字段 → 沿用 base 设置
```

### 变体文件结构

每个 `variants/*.json` 包含以下区块（均为可选，仅需写与基础配置不同的部分）：

| 区块 | 说明 | 示例 |
|------|------|------|
| `_variant_summary` | 变体元信息（id、subject_count、参考图） | 必需，用于标识 |
| `layout` | 主体布局（anchor、scale、extraction） | 核心区别所在 |
| `reference_subjects_info` | **精确放置参考数据**（主体位置、面积、旋转等） | Agent 精确放置的依据 |
| `agent_placement_usage` | **放置使用说明**（如何使用 reference_subjects_info） | Agent 参考 |
| `text_overrides` | 文字样式覆盖（字号、圆环半径） | 适配不同主体密度 |
| `normalization_overrides` | 归一化覆盖 | 单主体关闭，多主体开启 |
| `validation_overrides` | 校验阈值覆盖 | 多主体允许更小面积 |
| `pipeline_overrides` | 流程参数覆盖 | 三主体需更严格碰撞检测 |
| `agent_notes` | Agent 决策指引 | 常见问题、质量清单 |

### reference_subjects_info（精确放置参考）

> **重要**：此字段提供参考图中主体的精确位置和尺寸信息，供 Agent 实现精确放置。

```json
{
  "reference_subjects_info": [
    {
      "subject_index": 1,
      "name": "主体图片",
      "original_size": { "width": 1503, "height": 1336, "unit": "px" },
      "display_size": { "width": 552, "height": 491, "unit": "px" },
      "scale": { "x": 0.37, "y": 0.37 },
      "position": { "left": 531, "top": 507, "unit": "px" },
      "position_percent": { "left": 52, "top": 49, "unit": "%" },
      "center": { "x": 807, "y": 752, "unit": "px" },
      "center_percent": { "x": 79, "y": 73, "unit": "%" },
      "size_percent": { "width": 54, "height": 48, "unit": "%" },
      "bounding_rect": { "left": 195, "top": 192, "width": 671, "height": 630, "unit": "px" },
      "area_ratio": { "value": 25.85, "unit": "%" },
      "rotation": 343,
      "flip": { "horizontal": false, "vertical": false },
      "opacity": 1
    }
  ]
}
```

| 字段 | 类型 | 说明 |
|-----|------|------|
| subject_index | int | 主体索引（从 1 开始） |
| center_percent | object | **主体视觉中心的百分比位置**（核心定位参数） |
| area_ratio | object | **主体面积占画布比例**（核心缩放参数） |
| rotation | int | 旋转角度（度） |
| flip | object | 翻转配置：horizontal、vertical |
| opacity | float | 透明度（0-1） |
| original_size | object | 原始图片尺寸 |
| display_size | object | 显示尺寸 |
| bounding_rect | object | 边界矩形 |

### agent_placement_usage（放置使用说明）

```json
{
  "agent_placement_usage": {
    "primary": "使用 reference_subjects_info 数组中每个主体的 center_percent 和 area_ratio 作为放置参考",
    "positioning": "将每个主体的视觉中心定位到对应的 center_percent 百分比位置",
    "scaling": "调整每个主体的大小使其面积占比接近对应的 area_ratio.value",
    "tolerance": {
      "position": "±5%",
      "area_ratio": "±3%"
    }
  }
}
```

> **Agent 使用方法**：
> 1. 读取 `center_percent.x` 和 `center_percent.y` 作为 anchor 参数
> 2. 根据 `area_ratio.value` 计算合适的 scale 值
> 3. 应用 `rotation`、`flip`、`opacity` 参数
> 4. 验证放置结果是否在容差范围内

### 注册变体 (config.json)

```json
{
  "variants": {
    "available": [
      { "id": "single", "file": "variants/single.json", "subject_count": 1, "label": "单主体" },
      { "id": "double", "file": "variants/double.json", "subject_count": 2, "label": "双主体" },
      { "id": "triple", "file": "variants/triple.json", "subject_count": 3, "label": "三主体" }
    ],
    "default": "single",
    "max_subjects": 3,
    "auto_select": true,
    "auto_select_rule": "根据用户上传图片数量自动选择对应变体"
  }
}
```

---

## 图层层级规范 (Z-Order)

图层从底到顶的渲染顺序：

```
Layer 10: effects/glow.png         # 顶层特效
Layer 9:  text_headers              # 文字头（多个）
Layer 8:  decorations               # 装饰元素
Layer 7:  frames                    # 边框
Layer 6:  subjects                  # 主体（宠物/人物）
Layer 5:  masks                     # 蒙版
Layer 4:  backgrounds/overlay.png   # 叠加背景
Layer 3:  backgrounds/base.png      # 基础背景
```

### 配置方式

```json
{
  "layers": {
    "order": [
      "background",
      "overlay",
      "mask",
      "subjects",
      "frame",
      "decorations",
      "text",
      "effects"
    ],
    "background": {
      "path": "backgrounds/base.png",
      "z_index": 0
    },
    "overlay": {
      "path": "backgrounds/overlay.png",
      "z_index": 1,
      "blend_mode": "multiply",
      "opacity": 0.8
    },
    "frame": {
      "path": "elements/frames/circle_frame.png",
      "z_index": 5,
      "enabled": true
    },
    "effects": {
      "path": "elements/effects/glow.png",
      "z_index": 10,
      "blend_mode": "screen",
      "opacity": 0.6
    }
  }
}
```

---

## Agent 摘要规范 (_agent_summary / _variant_summary)

> Agent 读取模板时，优先解析这些摘要字段，快速理解任务类型和执行流程。

### config.json 中的 `_agent_summary`

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_type` | enum | 任务类型：`extraction_composition` / `text_only` / `filter` / `generation` |
| `extraction_target` | enum | 抠图目标：`head` / `fullBody` / `object` / `none` |
| `composition_shape` | enum | 合成形状：`circle` / `rectangle` / `custom` |
| `text_enabled` | boolean | 是否包含文字图层 |
| `max_subjects` | integer | 最大主体数量 |
| `loading` | object | 加载规则（基础配置、变体配置、合并规则） |
| `workflow` | object | 工作流程步骤（每步的 config_path、decision_field、adjustable_fields） |
| `decisions` | array | 决策规则（input_field → output_field 的映射） |
| `must_read` | array | 必须读取的配置路径 |
| `use_default_if_normal` | array | 无异常时使用默认值的配置路径 |
| `forbidden` | array | 禁止操作（check 条件、action 动作） |

```json
{
  "_agent_summary": {
    "task_type": "extraction_composition",
    "extraction_target": "head",
    "composition_shape": "circle",
    "text_enabled": true,
    "max_subjects": 3,

    "loading": {
      "base_config": "config.json",
      "variant_config": "variants/{variant_id}.json",
      "variant_select_by": "subject_count",
      "merge_rule": "variant_override_base"
    },

    "workflow": {
      "step_1_init": {
        "action": "select_variant",
        "input": "subject_count",
        "config_path": "variants.available",
        "output": "variant_id"
      }
    },

    "decisions": [
      {
        "id": "variant_select",
        "input_field": "subject_count",
        "output_field": "variant_id",
        "mapping": { "1": "single", "2": "double", "3": "triple" }
      }
    ],

    "must_read": ["template_meta", "variants.available", "layout.subjects[]"],
    "use_default_if_normal": ["fix_rules", "color_themes"],

    "forbidden": [
      {
        "id": "outside_safe_area",
        "check": "constraints.safe_zone",
        "action": "clamp_to_bounds"
      }
    ]
  }
}
```

### variants/*.json 中的 `_variant_summary`

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | string | 变体标识符 |
| `subject_count` | integer | 适用的主体数量 |
| `reference_image` | string | 参考图路径 |
| `trigger` | object | 触发条件（field、operator、value） |
| `layout_type` | enum | 布局类型：`center` / `horizontal_offset` / `inverted_triangle` / `grid` |
| `key_params` | object | 核心参数摘要（subjects 的 anchor、scale、z_index） |
| `overrides` | object | 对 base config 的覆盖（JSON Path → 新值） |
| `adjustments` | array | 调整规则（trigger → action → target） |

```json
{
  "_variant_summary": {
    "id": "double",
    "subject_count": 2,
    "reference_image": "../references/double_example.png",

    "trigger": {
      "field": "subject_count",
      "operator": "==",
      "value": 2
    },

    "layout_type": "horizontal_offset",
    "key_params": {
      "subjects": [
        { "id": "subject_a", "anchor": [0.35, 0.48], "scale": 0.38, "z_index": 3 },
        { "id": "subject_b", "anchor": [0.65, 0.52], "scale": 0.40, "z_index": 4 }
      ],
      "min_gap": 0.03
    },

    "overrides": {
      "normalization.enabled": true,
      "validation.overlap_threshold": 0.12,
      "text.headers[header_circle].path.radius": 340
    },

    "adjustments": [
      {
        "trigger": "overlap_covers_face",
        "action": "increase_gap",
        "target": "layout.subjects[].anchor"
      }
    ]
  }
}
```

---

## 配置文件完整规范 (config.json)

### 1. 基础信息

```json
{
  "$schema": "../_schema.json",
  "id": "template_reference_example",
  "name": "模板参考案例 - 清新粉蓝",
  "version": "2.0",
  "description": "宠物圆形定制模板参考实现。支持 1-3 个主体，不同数量有独立变体配置。",
  "tags": ["宠物", "清新", "粉色", "圆形", "头像", "参考案例"],
  "author": "auto-design",
  "created": "2026-01-01",
  "updated": "2026-02-06"
}
```

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| $schema | string | 否 | JSON Schema 引用 |
| id | string | 是 | 唯一标识符，格式：`[a-z0-9-]+` |
| name | string | 是 | 显示名称 |
| name_en | string | 否 | 英文名称 |
| version | string | 是 | 版本号 |
| description | string | 否 | 模板描述 |
| tags | array | 否 | 标签列表 |
| author | string | 否 | 作者 |
| created | string | 否 | 创建日期 |
| updated | string | 否 | 更新日期 |

---

### 1.5 模板元信息 (template_meta)

> 告诉 Agent 这是什么类型的设计，Agent 据此决定处理策略。

```json
{
  "template_meta": {
    "category": "pet_customization",
    "sub_category": "circular_portrait",
    "target_product": "地毯",
    "design_style": "清新可爱",
    "subject_type": "pet",
    "subject_hint": "宠物全身照或半身照"
  }
}
```

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| category | string | 是 | 类别：`pet_customization` / `portrait` / `product_display` / `social_media` / `print_design` / `general` |
| sub_category | string | 否 | 子类别 |
| target_product | string | 否 | 目标产品（地毯/抱枕/海报等） |
| design_style | string | 否 | 设计风格 |
| subject_type | string | 是 | 主体类型：`pet` / `person` / `product` / `generic` |
| subject_hint | string | 推荐 | 输入图片说明 |

> **Agent 依赖此字段**：Agent 根据 `subject_type` 选择合适的抠图模型和处理策略，根据 `category` 理解设计意图。

---

### 2. 画布配置 (canvas)

```json
{
  "canvas": {
    "width": 1024,
    "height": 1024,
    "aspect_ratio": "1:1",
    "background_color": "#FFFFFF",
    "safe_area": {
      "margin": 50,
      "padding": 20
    }
  }
}
```

| 字段 | 类型 | 说明 |
|-----|------|------|
| width | int | 画布宽度（像素） |
| height | int | 画布高度（像素） |
| aspect_ratio | string | 宽高比 |
| background_color | string | 背景色（HEX） |
| safe_area.margin | int | 安全区域外边距 |
| safe_area.padding | int | 安全区域内边距 |

---

### 3. 图层配置 (layers)

```json
{
  "layers": {
    "order": ["background", "overlay", "subjects", "frame", "text", "effects"],
    
    "background": {
      "path": "backgrounds/base.png",
      "z_index": 0,
      "type": "circle",
      "fit": "cover"
    },
    
    "overlay": {
      "path": "backgrounds/overlay.png",
      "z_index": 1,
      "enabled": false,
      "blend_mode": "multiply",
      "opacity": 0.8
    },
    
    "frame": {
      "path": "elements/frames/circle_frame.png",
      "z_index": 5,
      "enabled": true,
      "anchor": [0.5, 0.5],
      "scale": 1.0
    },
    
    "decorations": [
      {
        "id": "ribbon_top",
        "path": "elements/decorations/ribbon.png",
        "z_index": 6,
        "anchor": [0.5, 0.1],
        "scale": 0.3,
        "rotation": 0,
        "enabled": true
      },
      {
        "id": "stars",
        "path": "elements/decorations/stars.png",
        "z_index": 7,
        "anchor": [0.8, 0.2],
        "scale": 0.2,
        "opacity": 0.8
      }
    ],
    
    "effects": {
      "path": "elements/effects/glow.png",
      "z_index": 10,
      "blend_mode": "screen",
      "opacity": 0.6,
      "enabled": false
    }
  }
}
```

#### 图层通用属性

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| path | string | - | 相对路径 |
| z_index | int | 0 | 层级顺序 |
| enabled | boolean | true | 是否启用 |
| anchor | [float, float] | [0.5, 0.5] | 锚点位置 (0-1) |
| scale | float | 1.0 | 缩放比例 |
| rotation | float | 0 | 旋转角度（度） |
| opacity | float | 1.0 | 不透明度 (0-1) |
| blend_mode | string | "normal" | 混合模式 |
| fit | string | "none" | 适应方式：cover/contain/none |

#### 混合模式 (blend_mode)

| 值 | 说明 |
|---|------|
| normal | 正常 |
| multiply | 正片叠底 |
| screen | 滤色 |
| overlay | 叠加 |
| soft_light | 柔光 |
| hard_light | 强光 |

---

### 4. 主体布局配置 (layouts)

```json
{
  "layouts": {
    "max_subjects": 3,
    "supported_counts": [1, 2, 3],

    "single": {
      "subject_a": {
        "scale": 0.45,
        "scale_range": [0.35, 0.55],
        "anchor": [0.5, 0.5],
        "anchor_bounds": {
          "x": [0.30, 0.70],
          "y": [0.42, 0.62]
        },
        "z_index": 3,
        "extraction": {
          "mode": "auto",
          "hint": "fullBody",
          "recommended_model": "birefnet",
          "fallback_model": "rembg",
          "feather": 1
        }
      }
    },
    
    "double": {
      "subject_a": {
        "scale": 0.28,
        "scale_range": [0.20, 0.40],
        "anchor": [0.36, 0.50],
        "anchor_bounds": {
          "x": [0.20, 0.50],
          "y": [0.35, 0.65]
        },
        "z_index": 3,
        "extraction": {
          "mode": "auto",
          "hint": "fullBody",
          "recommended_model": "birefnet",
          "fallback_model": "rembg",
          "feather": 1
        }
      },
      "subject_b": {
        "scale": 0.32,
        "scale_range": [0.22, 0.42],
        "anchor": [0.64, 0.50],
        "anchor_bounds": {
          "x": [0.50, 0.80],
          "y": [0.35, 0.65]
        },
        "z_index": 4,
        "extraction": {
          "mode": "auto",
          "hint": "fullBody",
          "recommended_model": "birefnet",
          "fallback_model": "rembg",
          "feather": 1
        }
      },
      "global_scale": 1.0,
      "group_center": [0.5, 0.53],
      "min_gap": 0.05,
      "arrangement": "horizontal"
    },
    
    "triple": {
      "subject_a": {
        "scale": 0.25,
        "scale_range": [0.18, 0.35],
        "anchor": [0.25, 0.50],
        "anchor_bounds": { "x": [0.15, 0.40], "y": [0.35, 0.65] },
        "z_index": 3,
        "extraction": { "mode": "auto", "hint": "fullBody", "recommended_model": "birefnet", "fallback_model": "rembg", "feather": 1 }
      },
      "subject_b": {
        "scale": 0.28,
        "scale_range": [0.20, 0.38],
        "anchor": [0.50, 0.45],
        "anchor_bounds": { "x": [0.35, 0.65], "y": [0.30, 0.60] },
        "z_index": 4,
        "extraction": { "mode": "auto", "hint": "fullBody", "recommended_model": "birefnet", "fallback_model": "rembg", "feather": 1 }
      },
      "subject_c": {
        "scale": 0.25,
        "scale_range": [0.18, 0.35],
        "anchor": [0.75, 0.50],
        "anchor_bounds": { "x": [0.60, 0.85], "y": [0.35, 0.65] },
        "z_index": 3,
        "extraction": { "mode": "auto", "hint": "fullBody", "recommended_model": "birefnet", "fallback_model": "rembg", "feather": 1 }
      },
      "arrangement": "triangle",
      "min_gap": 0.04
    },

    "auto_layout_rules": {
      "strategy": "grid",
      "padding": 0.05,
      "gap": 0.03,
      "scale_by_count": { "1": 0.45, "2": 0.35, "3": 0.30 }
    }
  }
}
```

#### 布局顶层属性

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| max_subjects | int | 是 | 最大支持主体数量 |
| supported_counts | int[] | 是 | 支持的主体数量列表 |
| auto_layout_rules | object | 推荐 | 无预设时的自动布局规则 |

#### 主体属性

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| id | string | 是 | 主体唯一标识（如 `subject_1`） |
| label | string | 否 | 主体显示名称（如 `主体A`） |
| scale | float | 是 | 默认缩放比例 (0.05-1.0) |
| scale_range | [float, float] | 是 | 允许缩放范围 [min, max] |
| anchor | [float, float] | 是 | 锚点位置 [x, y] (0-1) |
| anchor_bounds | object | 是 | 锚点允许范围 |
| z_index | int | 是 | 层级（决定前后关系，数值越大越靠上） |
| rotation | float | 否 | 旋转角度（度），正值顺时针 |
| flip | object | 否 | 翻转配置：`{"horizontal": bool, "vertical": bool}` |
| opacity | float | 否 | 透明度 (0-1)，默认 1.0 |
| extraction | object | 推荐 | 抠图配置（Agent 参考） |

#### 抠图配置 (extraction) - Agent 参考

| 字段 | 类型 | 说明 |
|-----|------|------|
| mode | string | `auto` / `basic` / `advanced` |
| hint | string | `fullBody` / `head` / `auto` |
| recommended_model | string | 推荐模型（如 `birefnet`） |
| fallback_model | string | 降级模型（如 `rembg`） |
| feather | int | 羽化像素 |

> **Agent 决策**：`extraction` 是参考配置，Agent 根据实际图片特征可调整模型和参数（见 `agent-skill-mode.mdc` 路径选择规则）。

#### 布局全局属性

| 字段 | 类型 | 说明 |
|-----|------|------|
| global_scale | float | 整体缩放因子 |
| group_center | [float, float] | 组合中心点 |
| min_gap | float | 主体间最小间距 |
| arrangement | string | 排列方式：horizontal/vertical/triangle/grid |

---

### 5. 文字头配置 (text)

支持多个独立的文字头样式：

```json
{
  "text": {
    "enabled": true,
    "default_preset": "qingxin",
    
    "headers": [
      {
        "id": "header_top",
        "type": "arc",
        "position": "top",
        "enabled": true,
        "text": {
          "default": "LOVE YOU",
          "placeholder": "顶部文字",
          "max_length": 20
        },
        "style": {
          "font": "Happy",
          "font_size": 56,
          "font_weight": "normal",
          "color": "#FFFFFF",
          "stroke_color": "#FF69B4",
          "stroke_width": 2,
          "letter_spacing": 5,
          "shadow": {
            "enabled": false,
            "color": "#000000",
            "blur": 4,
            "offset": [2, 2]
          }
        },
        "path": {
          "radius": 400,
          "start_offset": 25,
          "end_offset": 75,
          "direction": "clockwise",
          "arc_angle": 120
        },
        "transform": {
          "top": -20,
          "angle": 0
        }
      },
      
      {
        "id": "header_circle",
        "type": "circle",
        "position": "center",
        "enabled": true,
        "text": {
          "default": "小满 小满 小满 小满 小满 小满",
          "repeat": true,
          "separator": " "
        },
        "style": {
          "font": "AaHuanLeBao",
          "font_size": 48,
          "color": "#F5A9B8",
          "stroke_color": "#FFFFFF",
          "stroke_width": 1
        },
        "path": {
          "radius": 350,
          "direction": "clockwise",
          "start_offset": 0
        }
      },
      
      {
        "id": "header_bottom",
        "type": "arc",
        "position": "bottom",
        "enabled": true,
        "text": {
          "default": "FOREVER",
          "placeholder": "底部文字"
        },
        "style": {
          "font": "Microsoft YaHei",
          "font_size": 42,
          "color": "#D4AF37",
          "stroke_color": "#8B6914",
          "stroke_width": 1
        },
        "path": {
          "radius": 380,
          "start_offset": 60,
          "end_offset": 90,
          "direction": "counterclockwise",
          "arc_angle": 60
        },
        "transform": {
          "top": 20
        }
      },
      
      {
        "id": "header_wave",
        "type": "wave",
        "position": "bottom",
        "enabled": false,
        "text": {
          "default": "Happy Birthday"
        },
        "style": {
          "font": "Happy",
          "font_size": 36,
          "color": "#FFD700"
        },
        "path": {
          "amplitude": 20,
          "frequency": 2,
          "width": 600
        }
      }
    ],
    
    "presets": {
      "qingxin": {
        "description": "清新风格",
        "headers": ["header_top", "header_circle"]
      },
      "elegant": {
        "description": "优雅风格",
        "headers": ["header_top", "header_bottom"]
      },
      "playful": {
        "description": "活泼风格",
        "headers": ["header_circle", "header_wave"]
      },
      "full": {
        "description": "完整风格",
        "headers": ["header_top", "header_circle", "header_bottom"]
      }
    }
  }
}
```

#### headers 字段说明

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| id | string | 是 | 唯一标识符 |
| type | string | 是 | 路径类型：circle/arc/wave/line |
| position | string | 否 | 位置提示：top/center/bottom |
| enabled | boolean | 否 | 是否启用，默认 true |
| text | object | 是 | 文字内容配置 |
| style | object | 是 | 样式配置 |
| path | object | 是 | 路径参数 |
| transform | object | 否 | 变换参数 |

#### text 对象

| 字段 | 类型 | 说明 |
|-----|------|------|
| default | string | 默认文字内容 |
| placeholder | string | 占位提示文字 |
| max_length | int | 最大字符数 |
| repeat | boolean | 是否重复填充路径 |
| separator | string | 重复时的分隔符 |

#### style 对象

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| font | string | "Microsoft YaHei" | 字体名称 |
| font_size | int | 48 | 字体大小 |
| font_weight | string | "normal" | 字重：normal/bold |
| color | string | "#FFFFFF" | 文字颜色（HEX） |
| stroke_color | string | null | 描边颜色 |
| stroke_width | int | 0 | 描边宽度 |
| letter_spacing | int | 0 | 字间距 |
| shadow | object | null | 阴影配置 |

#### path 对象（按类型）

**circle/circular 类型：**

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| radius | int | 350 | 圆形半径（像素） |
| radius_percent | int | 80 | 圆形半径（相对画布短边的百分比，优先于 radius） |
| direction | string | "clockwise" | 方向：clockwise/counterclockwise |
| start_angle | int | 0 | 起始角度（度），0 表示 12 点方向 |
| start_offset | int | 0 | 起始偏移（0-100%，旧格式兼容） |
| group_count | int | null | 文字分组数量，null 表示自动计算填满 360 度 |
| group_spacing | int | 15 | 组间距（度） |
| char_spacing | int | 4 | 字符间距（度） |
| auto_adjust | bool | false | 是否自动调整间距以完美填满 360 度 |

**arc 类型：**

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| radius | int | 400 | 弧形半径 |
| arc_angle | int | 120 | 弧形角度（度） |
| start_offset | int | 25 | 起始偏移（0-100%） |
| end_offset | int | 75 | 结束偏移（0-100%） |
| direction | string | "clockwise" | 方向 |

**wave 类型：**

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| amplitude | int | 20 | 波浪振幅 |
| frequency | int | 2 | 波浪频率 |
| width | int | 600 | 波浪宽度 |

#### transform 对象（Fabric.js 格式）

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| left | int | null | X 坐标（像素） |
| top | int | null | Y 坐标（像素） |
| scaleX | float | 1.0 | X 轴缩放 |
| scaleY | float | 1.0 | Y 轴缩放 |
| angle | float | 0 | 旋转角度（度） |
| originX | string | "center" | X 轴原点：left/center/right |
| originY | string | "center" | Y 轴原点：top/center/bottom |

> **Fabric.js 兼容**：所有字段与 Fabric.js 对象属性对齐，便于前端编辑器交互。
> 
> **废弃字段**：`offset_x`、`offset_y`、`rotation` 已废弃，请使用 `left`、`top`、`angle` 代替。

#### algorithm 对象（运行时数据）

> **重要**：`algorithm` 是 **运行时生成的数据**，用于存储文字渲染优化的计算结果。
> 模板配置中可以不定义此字段，由 path_text.py 渲染时自动生成并保存。

| 字段 | 类型 | 说明 |
|-----|------|------|
| use_optimization | boolean | 是否使用了自动优化 |
| total_angle_used | float | 总使用角度（度） |
| can_fit_circle | boolean | 文字是否能完整填满圆环 |
| char_width_factors | array | 字符宽度因子列表（用于复现渲染结果） |

```json
"algorithm": {
  "use_optimization": true,
  "total_angle_used": 394.14,
  "can_fit_circle": true,
  "char_width_factors": [
    {"char": "示", "width_factor": 1, "type": "chinese"},
    {"char": "例", "width_factor": 1, "type": "chinese"}
  ]
}
```

---

### 6. 约束配置 (constraints)

```json
{
  "constraints": {
    "general": {
      "anchor_x": [0.2, 0.8],
      "anchor_y": [0.25, 0.75]
    },
    "circle": {
      "anchor_x": [0.30, 0.70],
      "anchor_y": [0.42, 0.62],
      "description": "圆形背景时的特殊约束"
    },
    "safe_zone": {
      "enabled": true,
      "margin": 0.1,
      "description": "主体不能超出安全区域"
    }
  }
}
```

---

### 7. 归一化配置 (normalization)

```json
{
  "normalization": {
    "enabled": true,
    "factor_clamp": [0.75, 1.25],
    "scale_clamp": [0.65, 1.0],
    "circle_factor_clamp": [0.80, 1.20],
    "visual_area_target": 0.15,
    "description": "多主体视觉面积归一化参数"
  }
}
```

| 字段 | 类型 | 说明 |
|-----|------|------|
| factor_clamp | [float, float] | 归一化因子范围 |
| scale_clamp | [float, float] | 缩放范围限制 |
| visual_area_target | float | 目标视觉面积占比 |

---

### 8. 验证规则 (validation)

```json
{
  "validation": {
    "subject_ratio": {
      "min": 0.15,
      "max": 0.6,
      "description": "主体占画布比例"
    },
    "alpha_ratio": {
      "min": 0.05,
      "max": 0.6,
      "circle_min": 0.08,
      "circle_max": 0.45,
      "description": "抠图后透明度比例"
    },
    "overlap_threshold": 0.1,
    "max_connected_component_ratio": 0.8,
    "aspect_ratio": {
      "min": 0.6,
      "max": 1.8,
      "circle_min": 0.7,
      "circle_max": 1.6,
      "description": "主体长宽比限制"
    },
    "quality": {
      "min_resolution": [256, 256],
      "max_resolution": [4096, 4096],
      "min_dpi": 72
    }
  }
}
```

---

### 9. 意图映射 (intent_mapping)

```json
{
  "intent_mapping": {
    "大一点": { "param": "scale", "delta": 0.05 },
    "小一点": { "param": "scale", "delta": -0.05 },
    "大很多": { "param": "scale", "delta": 0.10 },
    "小很多": { "param": "scale", "delta": -0.10 },
    "往左移": { "param": "anchor_x", "delta": -0.05 },
    "往右移": { "param": "anchor_x", "delta": 0.05 },
    "往上移": { "param": "anchor_y", "delta": -0.05 },
    "往下移": { "param": "anchor_y", "delta": 0.05 },
    "左边大一点": { "target": "subject_a", "param": "scale", "delta": 0.05 },
    "右边小一点": { "target": "subject_b", "param": "scale", "delta": -0.05 },
    "文字大一点": { "target": "text", "param": "font_size", "delta": 4 },
    "文字颜色红色": { "target": "text", "param": "color", "value": "#FF0000" }
  }
}
```

| 字段 | 类型 | 说明 |
|-----|------|------|
| param | string | 要调整的参数名 |
| delta | float | 增量值 |
| value | any | 绝对值（覆盖式） |
| target | string | 目标对象：subject_a/subject_b/text/header_* |

---

### 10. 自动修复规则 (fix_rules)

```json
{
  "fix_rules": {
    "SUBJECT_TOO_SMALL": {
      "action": "scale",
      "params": { "delta": 0.1 },
      "max_attempts": 3
    },
    "SUBJECT_TOO_LARGE": {
      "action": "scale",
      "params": { "delta": -0.1 },
      "max_attempts": 3
    },
    "SUBJECT_OVERLAP": {
      "action": "adjust_anchor",
      "strategy": "spread",
      "params": { "min_gap": 0.05 }
    },
    "OUT_OF_BOUNDS": {
      "action": "clamp_anchor",
      "params": { "use_constraints": true }
    },
    "ASPECT_RATIO_INVALID": {
      "action": "reject",
      "message": "图片比例不符合要求"
    }
  }
}
```

---

### 11. 输出配置 (output)

```json
{
  "output": {
    "format": "png",
    "quality": 95,
    "resolution": {
      "default": [1024, 1024],
      "high": [2048, 2048],
      "print": [3000, 3000]
    },
    "naming": {
      "pattern": "{session_id}_{mode}_{version}.png",
      "example": "001_double_v003.png"
    },
    "watermark": {
      "enabled": false,
      "text": "auto-design",
      "position": "bottom_right",
      "opacity": 0.3
    }
  }
}
```

---

## 参考图配置 (references.json)

```json
{
  "references": [
    {
      "id": "ref_single",
      "filename": "single_example.png",
      "description": "单主体示例",
      "mode": "single",
      "is_primary": false
    },
    {
      "id": "ref_double",
      "filename": "double_example.png",
      "description": "双主体示例（推荐效果）",
      "mode": "double",
      "is_primary": true
    },
    {
      "id": "ref_triple",
      "filename": "triple_example.png",
      "description": "三主体示例",
      "mode": "triple"
    }
  ],
  "notes": [
    "参考图展示了模板的目标效果",
    "Agent 在介入时应先查看参考图",
    "调整时以参考图效果为目标"
  ]
}
```

---

## 字体配置 (fonts.json)

```json
{
  "default": "Microsoft YaHei",
  "zh": "Microsoft YaHei",
  "en": "Arial",
  "ru": "Arial",
  "ja": "Microsoft YaHei",
  
  "available": {
    "msyh.ttc": "Microsoft YaHei (微软雅黑)",
    "simhei.ttf": "SimHei (黑体)",
    "happy.ttf": "Happy (开心体)",
    "AaHuanLeBao-2.ttf": "Aa欢乐堡 (手写/活泼)"
  },
  
  "styles": {
    "qingxin": {
      "font": "Microsoft YaHei",
      "size": 48,
      "color": "#FFFFFF"
    },
    "elegant": {
      "font": "SimHei",
      "size": 42,
      "color": "#D4AF37"
    },
    "playful": {
      "font": "Happy",
      "size": 52,
      "color": "#FF6B6B"
    }
  },
  
  "fontForRender": {
    "happy": "happy.ttf",
    "Happy": "happy.ttf",
    "AaHuanLeBao": "AaHuanLeBao-2.ttf"
  }
}
```

---

### 11.5 处理流程配置 (pipeline)

> 定义图片从输入到输出的处理步骤，Agent 按此流程执行（流程固定、参数可调、异常可变）。
> 检查点（checkpoint）可直接绑定到 pipeline step，也可挂在 `_agent_summary.workflow` 的对应 step 上。

```json
{
  "pipeline": {
    "steps": [
      { "id": "receive",    "name": "接收图片",   "type": "input",          "order": 1, "enabled": true,
        "config": { "accept_formats": ["png", "jpg", "jpeg", "webp"], "max_file_size": 20 } },
      { "id": "resize",     "name": "预处理缩放", "type": "preprocessing",  "order": 2, "enabled": true,
        "config": { "max_size": 1024, "mode": "force", "maintain_aspect_ratio": true } },
      { "id": "extraction", "name": "主体抠图",   "type": "extraction",     "order": 3, "enabled": true,
        "config": { "model": "birefnet", "fallback": "rembg",
                    "post_process": { "feather": 1, "smooth_edge": true, "fill_holes": true } } },
      { "id": "crop",       "name": "自动裁剪",   "type": "postprocessing", "order": 4, "enabled": true },
      { "id": "normalize",  "name": "面积归一化", "type": "normalization",  "order": 5, "enabled": true,
        "condition": "subject_count > 1" },
      { "id": "placement",  "name": "智能放置",   "type": "placement",      "order": 6, "enabled": true,
        "config": { "use_layout_preset": true, "auto_adjust": true, "respect_safe_area": true } },
      { "id": "text",       "name": "文字渲染",   "type": "text",           "order": 7, "enabled": true },
      { "id": "compose",    "name": "图层合成",   "type": "composition",    "order": 8, "enabled": true },
      { "id": "output",     "name": "输出",       "type": "output",         "order": 9, "enabled": true,
        "config": { "format": "png", "quality": 95 } }
    ],
    "error_handling": {
      "on_step_fail": "retry",
      "max_retries": 3,
      "fallback": null
    }
  }
}
```

#### 步骤类型

| type | 说明 | 典型操作 |
|------|------|---------|
| input | 输入接收 | 接收图片、验证格式 |
| preprocessing | 预处理 | 缩放、格式转换 |
| extraction | 抠图 | 移除背景、分割主体 |
| postprocessing | 后处理 | 裁剪、羽化 |
| normalization | 归一化 | 多主体面积平衡 |
| placement | 放置 | 计算位置、大小 |
| text | 文字处理 | 渲染、样式调整 |
| composition | 合成 | 图层叠加 |
| output | 输出 | 导出最终图片 |

#### 每个 step 的字段

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| id | string | 是 | 步骤唯一 ID |
| name | string | 是 | 步骤名称 |
| type | string | 是 | 步骤类型（见上表） |
| order | int | 是 | 执行顺序 |
| enabled | bool | 是 | 是否启用 |
| condition | string | 否 | 条件表达式（如 `subject_count > 1`） |
| config | object | 否 | 步骤专属配置 |
| checkpoint | object | 否 | 绑定到该步骤的检查点配置（完全由模板定义） |
| subjectIndex | int | 否 | 主体索引（哪个主体执行此步骤），多主体时需要 |
| category | string | 否 | 步骤分类：`抠图` / `编辑` / `后处理` |
| api | string | 否 | 调用的 API 端点（如 `/api/biref-remove-bg`） |
| timestamp | int | 否 | 执行时间戳（运行时自动填充） |
| result | object | 否 | 执行结果（运行时自动填充，如 `{"success": true}`） |
| params | object | 否 | API 调用参数 |

> **Agent 权限**：流程步骤顺序固定（L0），参数可根据图片调整（L1），异常时可跳过/增加步骤（L2）。

#### 完整 step 示例（含运行时数据）

```json
{
  "id": "subject_1_step_1",
  "subjectIndex": 1,
  "order": 1,
  "timestamp": 1770345844930,
  "type": "extraction",
  "category": "抠图",
  "api": "/api/basic-remove-bg",
  "name": "背景识别抠图",
  "checkpoint": {
    "name": "after_extraction",
    "enabled": true,
    "description": "抠图后检查",
    "must_check": ["边缘质量", "背景残留", "特征完整性"],
    "must_rollback_if": ["边缘锯齿严重", "背景残留明显"],
    "forbidden_conclusions": ["差不多", "还行", "基本符合"],
    "required_output_format": "【强制检查点 - after_extraction】..."
  },
  "params": {
    "threshold": 0,
    "backgroundColors": [253, 196, 202],
    "highQuality": true
  },
  "result": {
    "success": true
  }
}
```

---

### 12. 输出配置 (output)

```json
{
  "output": {
    "format": "png",
    "quality": 95,
    "resolution": {
      "default": [1024, 1024],
      "high": [2048, 2048],
      "print": [3000, 3000]
    },
    "naming": {
      "pattern": "{session_id}_{mode}_{version}.png",
      "example": "001_double_v003.png"
    }
  }
}
```

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| format | string | 是 | 输出格式：`png` / `jpg` / `webp` |
| quality | int | 是 | 输出质量 1-100 |
| resolution.default | [int, int] | 是 | 默认分辨率 |
| resolution.high | [int, int] | 否 | 高清分辨率 |
| resolution.print | [int, int] | 否 | 印刷分辨率 |
| naming.pattern | string | 否 | 文件名模式 |

---

## 完整模板示例

完整的模板示例见：[template_reference_example/](template_reference_example/)

- **基础共享配置**：[config.json](template_reference_example/config.json) — 包含画布、图层、文字、约束、流程等所有变体共享的设置
- **单主体变体**：[variants/single.json](template_reference_example/variants/single.json) — 1 个主体的布局、抠图策略
- **双主体变体**：[variants/double.json](template_reference_example/variants/double.json) — 2 个主体的左右错落布局
- **三主体变体**：[variants/triple.json](template_reference_example/variants/triple.json) — 3 个主体的倒三角布局

> `template_reference_example/` 展示了「基础配置 + 变体配置」的分层架构，是新建模板时的最佳参考。Agent 先加载 config.json，再根据主体数量合并对应 variant。

多头文字模板示例见：[template02/config.json](template02/config.json)

---

## 版本历史

| 版本 | 日期 | 说明 |
|-----|------|------|
| 1.0 | 2026-02-05 | 初始版本，包含完整结构规范 |
| 1.1 | 2026-02-06 | 新增 template_meta、pipeline、output 章节；layouts 增加 extraction、auto_layout_rules；统一命名为 snake_case |
| 2.0 | 2026-02-06 | 重大重构：引入 variants/ 变体架构（按主体数量拆分独立配置）；重命名参考案例为 template_reference_example；config.json 保留共享配置，布局/抠图/文字覆盖移至 variants/*.json |
| 2.1 | 2026-02-06 | 新增 Agent 摘要规范：config.json 增加 `_agent_summary`（数据规范化的工作流程、决策规则、禁止操作），variants/*.json 增加 `_variant_summary`（触发条件、核心参数、调整规则） |
| 2.2 | 2026-02-07 | **与 fresh_blue_pink 模板对齐**：1) pipeline.steps 补充完整字段（subjectIndex、category、api、params、result）；2) 圆形文字 path 补充 radius_percent、group_count、group_spacing、char_spacing、auto_adjust；3) 新增 reference_subjects_info 和 agent_placement_usage 说明；4) 主体属性补充 rotation、flip、opacity；5) transform 对象补充 Fabric.js 兼容字段（scaleX、scaleY、angle、originX、originY） |
