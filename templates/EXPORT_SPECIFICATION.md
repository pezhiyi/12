# 通用平面设计模板导出规范

> **本规范用途**：指导**模板导出系统**按正确格式导出模板数据，确保 Agent 能正确消费和处理。

---

## 命名规范

> **重要**：`config.json` 中所有字段名使用 **snake_case** 格式。

本文档部分示例使用了 camelCase（如 `templateMeta`、`subjectPlacements`），在实际导出时需要转换为 snake_case：

| 本文档中的名称 | 实际 config.json 字段名 |
|--------------|----------------------|
| `templateMeta` | `template_meta` |
| `subjectPlacements` | `layouts` |
| `textElements` | `text` |
| `safeArea` | `safe_area` |
| `backgroundColor` | `background_color` |
| `cornerRadius` | `corner_radius` |
| `intentMapping` | `intent_mapping` |
| `subjectType` | `subject_type` |
| `subjectHint` | `subject_hint` |
| `autoLayoutRules` | `auto_layout_rules` |

完整的 snake_case 参考实现见 `template_reference_example/config.json`（基础共享配置）及 `template_reference_example/variants/` 目录（按主体数量区分的变体配置），内部结构规范见 `TEMPLATE_STRUCTURE.md`。

---

## 文档说明

### 谁应该阅读本规范

- 模板导出系统的开发者
- 模板设计师（了解需要配置哪些参数）

### 导出系统职责

```
┌─────────────────────┐                      ┌─────────────────────┐
│  模板设计系统       │  ───导出规范───→     │  auto_design 系统   │
│                     │                      │                     │
│  - 设计模板         │   config.json        │  - 接收用户图片     │
│  - 配置参数         │   素材文件/          │  - 按模板处理       │
│  - 导出数据         │   references/        │  - 输出设计图       │
└─────────────────────┘                      └─────────────────────┘
```

### 适用设计场景

- 宠物定制（头像、地毯、抱枕）
- 人像设计（证件照、艺术照、海报）
- 产品展示（商品图、广告图）
- 图文排版（名片、传单、海报）
- 社交媒体（头像、封面、帖子）

---

## Agent 处理逻辑（导出系统需理解）

```
用户输入 = 图片(1-12张) + [可选备注]

if 有特殊备注:
    Agent 理解备注，覆盖相关预设值
else:
    直接使用模板预设值

核心处理：主体抠图 → 按预设放置 → 叠加模板图层 → 输出
```

**关键点**：

- 模板预设 = 默认值（无备注时直接使用）
- 用户备注 = 覆盖值（Agent 智能理解并应用）
- 导出系统只需提供完整的预设值，Agent 负责智能处理

## 导出核心原则

### 1. 处理优先级

| 处理类型 | 需要导出什么 | Agent 如何处理 |

|---------|-------------|---------------|

| **主体处理** | 放置预设（位置、大小、布局） | 接收用户图片 → 抠图 → 按预设放置 |

| **文字处理** | 文字预设（内容、字体、样式） | 使用预设或按用户备注替换 |

| **图层合成** | 素材文件 + 图层顺序 | 直接使用，不修改 |

### 2. 预设 vs 备注

```
导出系统提供：完整的预设值（默认配置）
用户可能提供：特殊备注（覆盖预设）

Agent 处理逻辑：
  有备注 → 智能理解并覆盖相关预设
  无备注 → 直接使用预设值
```

**导出系统只需关注**：提供合理的预设值，不需要考虑用户备注（那是 Agent 的事）

### 3. 术语统一

- `subject`（主体）= 用户上传的图片（宠物/人像/产品等）
- `layer`（图层）= 模板素材（背景/前景/装饰等）
- `preset`（预设）= 默认配置值

---

## 导出清单概览

### 必须导出

| 项目 | 文件/字段 | 说明 |

|------|----------|------|

| 模板配置 | `config.json` | 所有配置参数 |

| 背景素材 | `素材/*.png` | 背景、前景、装饰等图层文件 |

| 参考效果图 | `单主体.png` 等 | Agent 对比效果用 |

### config.json 核心字段

```json
{
  "id": "必需 - 模板唯一标识",
  "name": "必需 - 模板名称",
  "canvas": "必需 - 画布配置（尺寸、形状）",
  "layers": "必需 - 图层列表（素材文件、顺序）",
  "subjectPlacements": "必需 - 主体放置预设（位置、大小）",
  "textElements": "可选 - 文字预设（有文字时必需）",
  "references": "推荐 - 参考图配置"
}
```

### 导出目录结构

```
{模板名称}/
├── config.json          # 模板配置（必需）
├── 素材/                # 图层素材（必需）
│   ├── 背景.png
│   ├── 前景.png
│   └── 装饰_xxx.png
├── 单主体.png           # 参考图（推荐）
├── 双主体.png
└── 三主体.png
```

---

## 完整参数清单

### 一、模板元信息（templateMeta）

> 描述这个模板的具体用途和特点，不影响核心结构

```json
{
  "templateMeta": {
    "category": "pet_customization",      // 模板类别
    "subCategory": "circular_portrait",   // 子类别
    "targetProduct": "地毯",              // 目标产品
    "designStyle": "清新可爱",            // 设计风格
    "suitableFor": ["宠物头像", "宠物写真", "萌宠定制"],
    "features": ["圆形画布", "圆形文字", "粉蓝配色"]
  }
}
```

#### 模板类别参考

| category | 说明 | 典型场景 |

|----------|------|---------|

| pet_customization | 宠物定制 | 宠物头像、宠物周边 |

| portrait | 人像设计 | 证件照、艺术照 |

| product_display | 产品展示 | 商品主图、广告图 |

| social_media | 社交媒体 | 头像、封面、帖子 |

| print_design | 印刷设计 | 名片、传单、海报 |

| general | 通用设计 | 不限定场景 |

### 二、基础信息（固定）

```json
{
  "id": "tpl_xxx",                    // 必需：唯一标识
  "name": "清新蓝粉",                  // 必需：显示名称
  "aliases": ["马卡龙", "粉蓝"],       // 必需：别名（用于搜索匹配）
  "version": "1.0",                   // 推荐：版本号
  "description": "适合宠物写真的清新风格模板",  // 必需：描述
  "tags": ["宠物", "清新", "圆形"],    // 必需：标签
  "createdAt": "2026-02-05",
  "updatedAt": "2026-02-05"
}
```

### 三、画布配置 (canvas)

```json
{
  "canvas": {
    "width": 1024,                    // 必需：画布宽度
    "height": 1024,                   // 必需：画布高度
    "aspectRatio": "1:1",             // 推荐：宽高比
    "backgroundColor": "rgba(255,255,255,0)",  // 必需：背景色
    
    // 画布形状配置（支持多种形状）
    "shape": {
      "type": "circle",               // 必需：rectangle/circle/rounded/custom
      "cornerRadius": 0,              // rounded 时的圆角半径
      "customPath": null              // custom 时的 SVG path
    },
    
    // 边框配置
    "border": {
      "enabled": true,
      "width": 2,
      "color": "#000000",
      "style": "solid"                // solid/dashed/dotted
    },
    
    // 安全区域（主体放置的有效区域）
    "safeArea": {
      "type": "auto",                 // auto/custom
      "margin": 50,                   // 像素边距
      "marginPercent": 0.05,          // 或百分比
      "customBounds": null            // 自定义边界 {minX, maxX, minY, maxY}
    },
    
    // 圆形画布特殊配置（shape.type=circle 时有效）
    "circularConfig": {
      "effectiveRadius": 0.45,        // 有效半径（相对于画布）
      "centerOffset": { "x": 0, "y": 0 }
    }
  }
}
```

#### 画布形状类型

| type | 说明 | 典型场景 |

|------|------|---------|

| rectangle | 矩形 | 海报、名片、产品图 |

| circle | 圆形 | 头像、徽章、地毯 |

| rounded | 圆角矩形 | 社交媒体、APP 图标 |

| custom | 自定义形状 | 特殊设计需求 |

### 四、图层配置（大部分只读）

> **重要**：大多数图层是**只读**的，Agent 只使用模板素材，不修改。

>

> **需要处理的只有**：

> - 主体图层（用户上传的图片，需要抠图、放置）

> - 文字图层（需要替换内容）

```json
{
  "layers": [
    {
      "id": "layer-bg-001",           // 必需：唯一ID
      "layerIndex": 0,                // 必需：层级索引（0=最底层）
      "type": "image",                // 必需：类型 image/text/group/shape
      "name": "背景图",               // 推荐：显示名称
      "semantic": "background",       // 推荐：语义标签（见下方说明）
      
      // ⭐ 可编辑性（核心属性）
      "editable": false,              // 是否可编辑，默认 false
      "editableProperties": [],       // 可编辑的属性列表（如 ["opacity", "visible"]）
      
      // 位置属性（只读图层固定，主体图层动态）
      "position": {
        "x": 512,                     // 中心X坐标
        "y": 512,                     // 中心Y坐标
        "xPercent": 50,               // 或百分比形式
        "yPercent": 50,
        "originX": "center",          // 变换原点
        "originY": "center"
      },
      
      // 尺寸属性
      "size": {
        "width": 2048,                // 原始宽度
        "height": 2048,               // 原始高度
        "scaleX": 0.6,                // X缩放
        "scaleY": 0.6,                // Y缩放
        "displayWidth": 1229,         // 显示宽度
        "displayHeight": 1229         // 显示高度
      },
      
      // 变换属性
      "transform": {
        "rotation": 0,                // 旋转角度
        "flipX": false,               // 水平翻转
        "flipY": false                // 垂直翻转
      },
      
      // 样式属性
      "style": {
        "opacity": 1,                 // 透明度 0-1
        "visible": true,              // 是否可见
        "blendMode": "normal",        // 混合模式
        "fill": null,                 // 填充色
        "stroke": null,               // 描边色
        "strokeWidth": 0              // 描边宽度
      },
      
      // 素材关联
      "asset": {
        "filename": "素材/xxx.png",   // 导出文件名
        "originalUrl": null           // 原始URL（如有）
      }
    }
  ],
  
  // 图层语义映射（Agent 决策用）
  "layerSemantics": {
    "background": ["layer-bg-001"],           // 背景图层（只读）
    "foreground": ["layer-fg-001"],           // 前景图层（只读）
    "subjectTarget": "layer-bg-001",          // 主体放置的目标图层
    "text": ["circular-text-001"],            // 文字图层（可编辑内容）
    "decorations": []                         // 装饰图层（只读）
  }
}
```

#### 图层可编辑性规则

| semantic | editable | 说明 |

|----------|----------|------|

| background | false | 背景层，直接使用模板素材 |

| foreground | false | 前景层，直接使用模板素材 |

| decoration | false | 装饰层，直接使用模板素材 |

| mask | false | 蒙版层，用于裁剪效果 |

| effect | false | 特效层，发光/阴影等 |

| text | **true** | 文字层，**可替换内容和样式** |

| subjectSlot | **true** | 主体槽位，**用户上传图片的放置位置** |

#### 图层处理行为

| 图层类型 | Agent 行为 |

|----------|-----------|

| 只读图层 | 直接加载模板素材，按配置合成，不做任何修改 |

| 文字图层 | 替换文字内容，可调整字体/颜色/大小 |

| 主体槽位 | **核心处理**：接收用户上传图片 → 抠图 → 放置 → 缩放调整 |

> **术语说明**: `subject`（主体）是通用术语，代表用户输入的核心元素：

> - 宠物定制场景 = 宠物照片

> - 人像设计场景 = 人物照片

> - 产品展示场景 = 产品图片

> - 通用场景 = 任意图片

### 五、主体放置配置（核心 - 最重要的处理部分）

> **核心能力**：这是模板最重要的配置，定义如何处理用户上传的图片（最多 12 张）

```json
{
  "subjectPlacements": {
    // 主体类型提示（帮助 Agent 理解场景）
    "subjectType": "pet",                      // pet/person/product/generic
    "subjectHint": "宠物头像或全身照",          // 输入图片说明
    
    // 支持的主体数量范围（最多 12 张）
    "supportedCounts": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    "maxCount": 12,                            // 最大支持数量
    "defaultCount": 1,
    
    // 不同数量的布局预设
    "layouts": {
      "1": {
        "name": "single",
        "description": "单主体居中",
        "slots": [
          {
            "id": "subject_1",
            "index": 0,
            
            // 位置配置（动态）
            "position": {
              "default": { "x": 50, "y": 50 },        // 默认位置（百分比）
              "range": {                               // 允许范围
                "minX": 30, "maxX": 70,
                "minY": 35, "maxY": 65
              },
              "shapeConstraint": {                     // 形状约束（根据画布形状）
                "type": "circular",                    // circular/rectangular/none
                "centerX": 50,
                "centerY": 50,
                "maxRadius": 40                        // 圆形：最大偏离中心百分比
              }
            },
            
            // 缩放配置（动态）
            "scale": {
              "default": 55,                           // 默认缩放百分比
              "range": { "min": 35, "max": 70 },       // 允许范围
              "autoFit": true,                         // 是否自动适配
              "targetAreaRatio": 0.25                  // 目标占画布面积比
            },
            
            // 层级配置
            "layer": {
              "targetLayerId": "layer-bg-001",         // 放置在哪个图层
              "position": "above",                     // above/below
              "zIndex": 5                              // 具体层级
            },
            
            // 主体提取配置（根据主体类型调整）
            "extraction": {
              "enabled": true,
              "mode": "auto",                          // auto/basic/advanced/none
              "hint": "Head",                          // 提取提示词（Agent 参考）
              "feather": 1,                            // 羽化百分比
              "autoUpscale": true,
              "autoCrop": true,
              "holeFilling": true
            },
            
            // 图片预处理
            "preprocessing": {
              "resize": {
                "enabled": true,
                "maxSize": 1024,
                "mode": "force",                       // force/adaptive
                "maintainAspectRatio": true
              },
              "compression": {
                "enabled": false,
                "maxFileSize": 8,                      // MB
                "quality": "high"
              }
            }
          }
        ]
      },
      
      "2": {
        "name": "double",
        "description": "双主体并排",
        "arrangement": "horizontal",                   // horizontal/vertical/diagonal
        "slots": [
          {
            "id": "subject_1",
            "index": 0,
            "position": {
              "default": { "x": 35, "y": 50 },
              "range": { "minX": 20, "maxX": 50, "minY": 35, "maxY": 65 }
            },
            "scale": {
              "default": 35,
              "range": { "min": 25, "max": 45 }
            },
            "layer": { "zIndex": 5 }
          },
          {
            "id": "subject_2",
            "index": 1,
            "position": {
              "default": { "x": 65, "y": 50 },
              "range": { "minX": 50, "maxX": 80, "minY": 35, "maxY": 65 }
            },
            "scale": {
              "default": 35,
              "range": { "min": 25, "max": 45 }
            },
            "layer": { "zIndex": 6 }
          }
        ],
        
        // 多主体关系约束
        "constraints": {
          "minGap": 5,                                 // 最小间距百分比
          "maxOverlap": 10,                            // 最大重叠百分比
          "balanceArea": true                          // 平衡视觉面积
        }
      },
      
      "3": {
        "name": "triple",
        "description": "三主体三角形布局",
        "arrangement": "triangle",                    // triangle/horizontal/vertical
        "slots": [ /* 3个槽位配置 */ ]
      },
      
      "4": {
        "name": "quad",
        "description": "四主体网格布局",
        "arrangement": "grid_2x2",                    // grid_2x2/horizontal/diamond
        "slots": [ /* 4个槽位配置 */ ]
      },
      
      "5": {
        "name": "five",
        "description": "五主体十字布局",
        "arrangement": "cross",                       // cross/arc/horizontal
        "slots": [ /* 5个槽位配置 */ ]
      },
      
      "6": {
        "name": "six",
        "description": "六主体两行布局",
        "arrangement": "grid_2x3",                    // grid_2x3/grid_3x2/circle
        "slots": [ /* 6个槽位配置 */ ]
      },
      
      // 7-12 主体的布局模式
      "7-9": {
        "arrangement": "grid_3x3",
        "description": "3x3 网格（部分空位）"
      },
      
      "10-12": {
        "arrangement": "grid_3x4",
        "description": "3x4 网格（部分空位）"
      }
    },
    
    // 布局自动计算规则（当没有预设时 Agent 使用）
    "autoLayoutRules": {
      "strategy": "grid",                             // grid/circle/freeform
      "padding": 5,                                   // 边距百分比
      "gap": 3,                                       // 间距百分比
      "scaleByCount": {                               // 主体数量对应的缩放
        "1": 55, "2": 35, "3": 30, "4": 28,
        "5": 25, "6": 22, "7": 20, "8": 18,
        "9": 16, "10": 15, "11": 14, "12": 13
      }
    }
  }
}
```

#### 布局模式参考

| 主体数量 | 推荐布局 | 缩放范围 |

|---------|---------|---------|

| 1 | 居中 | 45-65% |

| 2 | 水平并排 | 30-40% |

| 3 | 三角形/一行 | 25-35% |

| 4 | 2x2 网格 | 22-32% |

| 5-6 | 2x3 或 3x2 网格 | 18-28% |

| 7-9 | 3x3 网格 | 15-22% |

| 10-12 | 3x4 或 4x3 网格 | 12-18% |

### 六、文字配置（可编辑内容）

```json
{
  "textElements": {
    "circularTexts": [
      {
        "id": "circular-text-001",
        "layerId": "circular-text-xxx",
        
        // 内容配置
        "content": {
          "default": "示例文字",                       // 默认文字
          "placeholder": "请输入文字内容",             // 占位提示（通用）
          "maxLength": 20,                            // 最大长度
          "allowEmpty": false                         // 是否允许空
        },
        
        // 圆形路径配置
        "path": {
          "centerX": 512,                             // 中心X（像素）
          "centerY": 512,                             // 中心Y（像素）
          "radius": 80,                               // 半径（百分比）
          "radiusPixels": 409.6,                      // 半径（像素）
          "startAngle": 0,                            // 起始角度
          "direction": "clockwise"                    // clockwise/counterclockwise
        },
        
        // 重复配置
        "repeat": {
          "enabled": true,
          "groupCount": 6,                            // 重复组数
          "groupSpacing": 15,                         // 组间距（角度）
          "charSpacing": 4                            // 字符间距
        },
        
        // 样式配置
        "style": {
          "fontFamily": "Aa HuanLe Bao",              // 字体
          "fontSize": 62,                             // 字号
          "fontWeight": "normal",                     // 字重
          "fontStyle": "normal",                      // 斜体
          "color": "#fdc4ca",                         // 颜色
          "stroke": {                                 // 描边
            "enabled": false,
            "color": "#FFFFFF",
            "width": 2
          },
          "shadow": {                                 // 阴影
            "enabled": false,
            "color": "#000000",
            "blur": 4,
            "offsetX": 2,
            "offsetY": 2
          }
        },
        
        // 可调整范围（Agent 用）
        "adjustable": {
          "fontSize": { "min": 24, "max": 100 },
          "radius": { "min": 60, "max": 95 },
          "groupCount": { "min": 1, "max": 12 }
        }
      }
    ],
    
    "normalTexts": [
      {
        "id": "text-001",
        "content": { "default": "2026", "maxLength": 50 },
        "position": { "x": 512, "y": 900 },
        "style": {
          "fontFamily": "Microsoft YaHei",
          "fontSize": 24,
          "color": "#888888",
          "textAlign": "center"
        }
      }
    ]
  }
}
```

### 七、调整规则映射（Agent 决策用）

```json
{
  "intentMapping": {
    // 位置调整
    "往左移": { "target": "position.x", "delta": -5, "unit": "percent" },
    "往右移": { "target": "position.x", "delta": 5, "unit": "percent" },
    "往上移": { "target": "position.y", "delta": -5, "unit": "percent" },
    "往下移": { "target": "position.y", "delta": 5, "unit": "percent" },
    "左移一点": { "target": "position.x", "delta": -2, "unit": "percent" },
    "右移一点": { "target": "position.x", "delta": 2, "unit": "percent" },
    "左移很多": { "target": "position.x", "delta": -10, "unit": "percent" },
    "居中": { "target": "position", "value": { "x": 50, "y": 50 } },
    
    // 大小调整
    "大一点": { "target": "scale", "delta": 5, "unit": "percent" },
    "小一点": { "target": "scale", "delta": -5, "unit": "percent" },
    "大很多": { "target": "scale", "delta": 15, "unit": "percent" },
    "小很多": { "target": "scale", "delta": -15, "unit": "percent" },
    "放大一倍": { "target": "scale", "multiply": 2 },
    "缩小一半": { "target": "scale", "multiply": 0.5 },
    
    // 指定主体调整（多主体时）
    "左边大一点": { "target": "subject_1.scale", "delta": 5 },
    "右边小一点": { "target": "subject_2.scale", "delta": -5 },
    "第一个往左": { "target": "subject_1.position.x", "delta": -5 },
    "第二个往右": { "target": "subject_2.position.x", "delta": 5 },
    
    // 文字调整
    "文字大一点": { "target": "text.fontSize", "delta": 4, "unit": "px" },
    "文字小一点": { "target": "text.fontSize", "delta": -4, "unit": "px" },
    "文字红色": { "target": "text.color", "value": "#FF0000" },
    "文字白色": { "target": "text.color", "value": "#FFFFFF" },
    "文字加粗": { "target": "text.fontWeight", "value": "bold" },
    
    // 图层调整
    "隐藏文字": { "target": "text.visible", "value": false },
    "显示文字": { "target": "text.visible", "value": true },
    "降低透明度": { "target": "opacity", "delta": -0.2 },
    "提高透明度": { "target": "opacity", "delta": 0.2 }
  },
  
  // 同义词映射
  "synonyms": {
    "放大": "大一点",
    "缩小": "小一点",
    "左移": "往左移",
    "右移": "往右移",
    "上移": "往上移",
    "下移": "往下移"
  }
}
```

### 八、验证规则（Agent 决策用）

```json
{
  "validation": {
    // 输入图片验证
    "input": {
      "resolution": {
        "min": [256, 256],
        "max": [4096, 4096],
        "recommended": [1024, 1024]
      },
      "aspectRatio": {
        "min": 0.5,
        "max": 2.0,
        "circularRecommended": [0.7, 1.4]
      },
      "fileSize": {
        "max": 20,                                    // MB
        "recommended": 8
      },
      "format": ["png", "jpg", "jpeg", "webp"]
    },
    
    // 抠图结果验证
    "extraction": {
      "alphaRatio": {
        "min": 0.05,                                  // 最小非透明比例
        "max": 0.6,                                   // 最大非透明比例
        "circularMax": 0.45
      },
      "connectedComponents": {
        "maxRatio": 0.8                               // 最大连通区域比例
      }
    },
    
    // 放置结果验证
    "placement": {
      "subjectRatio": {
        "min": 0.1,                                   // 主体最小占比
        "max": 0.7                                    // 主体最大占比
      },
      "boundaryMargin": 0.05,                         // 边界最小距离
      "overlapThreshold": 0.15                        // 最大允许重叠
    },
    
    // 自动修复规则
    "autoFix": {
      "SUBJECT_TOO_SMALL": {
        "action": "scale",
        "params": { "delta": 10 },
        "maxAttempts": 3
      },
      "SUBJECT_TOO_LARGE": {
        "action": "scale",
        "params": { "delta": -10 },
        "maxAttempts": 3
      },
      "OUT_OF_BOUNDS": {
        "action": "clampPosition",
        "params": { "useConstraints": true }
      },
      "EXCESSIVE_OVERLAP": {
        "action": "spreadApart",
        "params": { "minGap": 5 }
      },
      "EXTRACTION_FAILED": {
        "action": "retry",
        "params": { "maxRetries": 2 }
      }
    }
  }
}
```

### 九、归一化配置（多主体平衡用）

```json
{
  "normalization": {
    "enabled": true,
    "mode": "visualArea",                             // visualArea/boundingBox
    
    // 视觉面积归一化
    "visualArea": {
      "targetRatio": 0.15,                            // 每个主体目标占比
      "factorRange": [0.75, 1.25],                    // 归一化因子范围
      "scaleRange": [0.65, 1.0]                       // 缩放范围
    },
    
    // 圆形画布特殊配置
    "circular": {
      "factorRange": [0.80, 1.20],
      "centerBias": 0.1                               // 向中心偏移的权重
    }
  }
}
```

### 十、参考图配置（效果验证用）

```json
{
  "references": {
    "1": {
      "filename": "单主体.png",
      "description": "1个主体的标准效果",
      "isPrimary": true
    },
    "2": {
      "filename": "双主体.png",
      "description": "2个主体的标准效果"
    },
    "3": {
      "filename": "三主体.png",
      "description": "3个主体的标准效果"
    }
  },
  
  // 参考图的用途说明
  "referenceUsage": {
    "positionReference": true,                        // 用于位置参考
    "scaleReference": true,                           // 用于大小参考
    "effectValidation": true,                         // 用于效果验证
    "userPreview": true                               // 用于用户预览
  }
}
```

> **参考图命名建议**:

> - 通用命名：`单主体.png`、`双主体.png`、`三主体.png`

> - 场景化命名：`单宠.png`、`单人.png`、`单品.png`（根据 templateMeta.category）

> - Agent 会根据参考图智能判断放置效果

### 十一、处理流程配置（Pipeline）- 核心新增

定义图片从输入到输出的完整处理流程，每个步骤可独立配置。

```json
{
  "pipeline": {
    "version": "1.0",
    "description": "主体图像处理流程",
    
    // 流程步骤定义（按顺序执行）
    "steps": [
      {
        "id": "step_receive",
        "name": "接收图片",
        "type": "input",
        "order": 1,
        "enabled": true,
        "config": {
          "targetLayer": "layer-bg-001",              // 放在哪个图层之上
          "layerPosition": "above",                   // above/below/replace
          "acceptFormats": ["png", "jpg", "jpeg", "webp"],
          "maxFileSize": 20                           // MB
        }
      },
      
      {
        "id": "step_resize",
        "name": "图片预处理-缩放",
        "type": "preprocessing",
        "order": 2,
        "enabled": true,
        "config": {
          "action": "resize",
          "maxSize": 1024,                            // 最大边长
          "mode": "force",                            // force/adaptive/none
          "maintainAspectRatio": true,
          "quality": 1.0,                             // 0-1
          "upscaleIfSmall": true                      // 小图是否放大
        }
      },
      
      {
        "id": "step_extraction",
        "name": "主体抠图",
        "type": "extraction",
        "order": 3,
        "enabled": true,
        "config": {
          "action": "removeBackground",
          "model": "birefnet",                        // 抠图模型选择
          "modelOptions": {
            "available": ["birefnet", "rembg", "sam2"],
            "fallback": "rembg"                       // 失败时降级模型
          },
          "mode": "basic",                            // basic/advanced/segment
          "target": "head",                           // head/fullBody/auto
          "prompt": "Head",                           // 分割提示词（SAM2用）
          "postProcess": {
            "feather": 1,                             // 羽化百分比
            "featherPixels": null,                    // 或固定像素
            "smoothEdge": true,                       // 边缘平滑
            "smoothRadius": 2,
            "fillHoles": true,                        // 填充空洞
            "removeNoise": true,                      // 去除噪点
            "noiseThreshold": 100                     // 噪点阈值（像素数）
          },
          "validation": {
            "minAlphaRatio": 0.05,                    // 最小非透明比例
            "maxAlphaRatio": 0.6,                     // 最大非透明比例
            "onFail": "retry"                         // retry/skip/error
          }
        }
      },
      
      {
        "id": "step_crop",
        "name": "自动裁剪",
        "type": "postprocessing",
        "order": 4,
        "enabled": true,
        "config": {
          "action": "autoCrop",
          "padding": 10,                              // 裁剪边距（像素）
          "paddingPercent": null,                     // 或百分比
          "minSize": [100, 100],                      // 最小尺寸
          "keepCenter": false                         // 是否保持原中心
        }
      },
      
      {
        "id": "step_normalize",
        "name": "视觉面积归一化",
        "type": "normalization",
        "order": 5,
        "enabled": true,
        "condition": "subjectCount > 1",              // 条件执行（多主体时）
        "config": {
          "action": "normalizeVisualArea",
          "targetRatio": 0.15,                        // 目标面积占比
          "referenceSubject": "largest",              // largest/first/average
          "factorRange": [0.75, 1.25],
          "scaleRange": [0.65, 1.0]
        }
      },
      
      {
        "id": "step_placement",
        "name": "智能放置",
        "type": "placement",
        "order": 6,
        "enabled": true,
        "config": {
          "action": "smartPlace",
          "useLayoutPreset": true,                    // 使用布局预设
          "layoutSource": "subjectPlacements.layouts", // 预设来源
          "positioning": {
            "mode": "visualCenter",                   // visualCenter/boundingBox/custom
            "anchorPoint": "center",                  // center/top/bottom
            "autoAdjust": true,                       // Agent 自动调整
            "adjustmentRange": {
              "position": 10,                         // 位置可调范围（百分比）
              "scale": 15                             // 大小可调范围（百分比）
            }
          },
          "constraints": {
            "respectSafeArea": true,
            "avoidOverlap": true,
            "minGap": 5
          }
        }
      },
      
      {
        "id": "step_secondary_extraction",
        "name": "二次抠图（可选）",
        "type": "extraction",
        "order": 7,
        "enabled": false,                             // 默认禁用
        "condition": "needsRefinement",               // 条件触发
        "config": {
          "action": "refineExtraction",
          "model": "sam2",
          "mode": "segment",
          "prompt": "主体轮廓",
          "mergeWithPrevious": true                   // 与上次结果合并
        }
      },
      
      {
        "id": "step_text_replace",
        "name": "文字替换",
        "type": "textProcessing",
        "order": 8,
        "enabled": true,
        "config": {
          "action": "replaceText",
          "mode": "all",                              // all/circular/normal/targeted
          "targets": [],                              // 指定目标（空=全部）
          "preserveStyle": true,                      // 保留原样式
          "circularText": {
            "enabled": true,
            "autoAdjustCount": true                   // 自动调整重复次数
          },
          "normalText": {
            "enabled": true
          }
        }
      },
      
      {
        "id": "step_compose",
        "name": "图层合成",
        "type": "composition",
        "order": 9,
        "enabled": true,
        "config": {
          "action": "composeLayers",
          "layerOrder": "byZIndex",                   // byZIndex/bySemantics/custom
          "blendModes": true,                         // 应用混合模式
          "applyEffects": true                        // 应用特效层
        }
      },
      
      {
        "id": "step_output",
        "name": "输出",
        "type": "output",
        "order": 10,
        "enabled": true,
        "config": {
          "action": "export",
          "format": "png",
          "quality": 95,
          "resolution": [1024, 1024],
          "colorSpace": "sRGB",
          "compression": {
            "enabled": false,
            "maxFileSize": 8
          }
        }
      }
    ],
    
    // 步骤依赖关系
    "dependencies": {
      "step_crop": ["step_extraction"],               // 裁剪依赖抠图完成
      "step_normalize": ["step_crop"],
      "step_placement": ["step_normalize"],
      "step_compose": ["step_placement", "step_text_replace"]
    },
    
    // 错误处理策略
    "errorHandling": {
      "onStepFail": "retry",                          // retry/skip/abort
      "maxRetries": 2,
      "retryDelay": 1000,                             // ms
      "fallbackPipeline": null                        // 降级流程ID
    },
    
    // 流程变体（不同场景）
    "variants": {
      "quick": {
        "description": "快速处理（跳过归一化）",
        "disabledSteps": ["step_normalize", "step_secondary_extraction"]
      },
      "highQuality": {
        "description": "高质量处理",
        "stepOverrides": {
          "step_extraction": {
            "config": { "model": "sam2", "mode": "advanced" }
          },
          "step_output": {
            "config": { "resolution": [2048, 2048], "quality": 100 }
          }
        }
      }
    }
  }
}
```

#### 步骤类型说明

| type | 说明 | 典型操作 |

|------|------|---------|

| input | 输入接收 | 接收图片、验证格式 |

| preprocessing | 预处理 | 缩放、压缩、格式转换 |

| extraction | 抠图 | 移除背景、分割主体 |

| postprocessing | 后处理 | 裁剪、羽化、降噪 |

| normalization | 归一化 | 多主体面积平衡 |

| placement | 放置 | 计算位置、大小 |

| textProcessing | 文字处理 | 替换、样式调整 |

| composition | 合成 | 图层叠加 |

| output | 输出 | 导出最终图片 |

#### 模型详细参数配置

```json
{
  "modelRegistry": {
    
    // ==================== 抠图模型 ====================
    "extraction": {
      
      "birefnet": {
        "id": "birefnet",
        "name": "BiRefNet",
        "description": "高精度边缘抠图，特别适合毛发",
        "provider": "replicate",
        "modelId": "lucataco/birefnet",
        "version": "latest",
        
        // 性能指标
        "performance": {
          "speed": "medium",           // fast/medium/slow
          "quality": "high",           // low/medium/high/highest
          "cost": 0.002,               // 美元/次
          "avgTime": 5                 // 秒
        },
        
        // 最佳使用场景
        "bestFor": ["hair", "fur", "complex_edges", "pets"],
        "notRecommendedFor": ["simple_shapes", "quick_preview"],
        
        // 输入参数
        "inputParams": {
          "image": {
            "type": "file",
            "required": true,
            "formats": ["png", "jpg", "jpeg", "webp"],
            "maxSize": 10,             // MB
            "maxResolution": [4096, 4096]
          }
        },
        
        // 输出格式
        "output": {
          "type": "image",
          "format": "png",
          "hasAlpha": true
        },
        
        // 后处理建议
        "postProcessRecommendations": {
          "feather": 1,
          "smoothEdge": true,
          "fillHoles": false           // BiRefNet 通常不需要
        }
      },
      
      "rembg": {
        "id": "rembg",
        "name": "RemBG (U2Net)",
        "description": "通用快速抠图，适合快速预览",
        "provider": "local",           // 可本地运行
        "modelId": "u2net",
        
        "performance": {
          "speed": "fast",
          "quality": "medium",
          "cost": 0,                   // 本地免费
          "avgTime": 2
        },
        
        "bestFor": ["simple_backgrounds", "quick_preview", "batch_processing"],
        "notRecommendedFor": ["fine_hair", "transparent_objects"],
        
        "inputParams": {
          "image": {
            "type": "file",
            "required": true,
            "maxSize": 20,
            "maxResolution": [4096, 4096]
          },
          "alpha_matting": {
            "type": "boolean",
            "default": false,
            "description": "启用精细边缘处理"
          },
          "alpha_matting_foreground_threshold": {
            "type": "integer",
            "default": 240,
            "range": [0, 255],
            "description": "前景阈值"
          },
          "alpha_matting_background_threshold": {
            "type": "integer",
            "default": 10,
            "range": [0, 255],
            "description": "背景阈值"
          }
        },
        
        "output": {
          "type": "image",
          "format": "png",
          "hasAlpha": true
        }
      },
      
      "sam2": {
        "id": "sam2",
        "name": "SAM 2 (Segment Anything)",
        "description": "提示词分割，可精确指定抠图区域",
        "provider": "replicate",
        "modelId": "meta/sam-2",
        
        "performance": {
          "speed": "slow",
          "quality": "highest",
          "cost": 0.005,
          "avgTime": 10
        },
        
        "bestFor": ["specific_parts", "head_only", "complex_scenes", "multiple_objects"],
        "notRecommendedFor": ["simple_full_body", "batch_quick"],
        
        "inputParams": {
          "image": {
            "type": "file",
            "required": true
          },
          "point_coords": {
            "type": "array",
            "description": "点击坐标 [[x,y], ...]",
            "example": [[512, 300]]
          },
          "point_labels": {
            "type": "array",
            "description": "点标签 1=前景 0=背景",
            "example": [1]
          },
          "box": {
            "type": "array",
            "description": "边界框 [x1,y1,x2,y2]",
            "example": [100, 100, 900, 900]
          },
          "text_prompt": {
            "type": "string",
            "description": "文字提示（如 'Head', 'Cat face'）",
            "example": "Head"
          },
          "multimask_output": {
            "type": "boolean",
            "default": false,
            "description": "输出多个候选蒙版"
          }
        },
        
        "output": {
          "type": "mask",
          "format": "png",
          "hasAlpha": true,
          "multipleResults": true      // 可能返回多个结果
        },
        
        // SAM2 特有配置
        "promptStrategies": {
          "head": {
            "text_prompt": "Head",
            "point_coords": "auto_detect_face",
            "description": "抠头部"
          },
          "fullBody": {
            "text_prompt": "Full body",
            "box": "auto_detect_bounds",
            "description": "抠全身"
          },
          "face": {
            "text_prompt": "Face",
            "description": "仅抠脸部"
          }
        }
      },
      
      "isnet": {
        "id": "isnet",
        "name": "IS-Net",
        "description": "高精度显著性检测",
        "provider": "replicate",
        
        "performance": {
          "speed": "medium",
          "quality": "high",
          "cost": 0.002,
          "avgTime": 4
        },
        
        "bestFor": ["salient_objects", "product_photos"],
        
        "inputParams": {
          "image": { "type": "file", "required": true }
        }
      }
    },
    
    // ==================== 图像增强模型 ====================
    "enhancement": {
      
      "real-esrgan": {
        "id": "real-esrgan",
        "name": "Real-ESRGAN",
        "description": "AI 超分辨率放大",
        "provider": "replicate",
        "modelId": "nightmareai/real-esrgan",
        
        "performance": {
          "speed": "medium",
          "quality": "high",
          "cost": 0.003,
          "avgTime": 8
        },
        
        "bestFor": ["low_resolution", "print_quality", "detail_enhancement"],
        
        "inputParams": {
          "image": { "type": "file", "required": true },
          "scale": {
            "type": "integer",
            "default": 2,
            "options": [2, 4],
            "description": "放大倍数"
          },
          "face_enhance": {
            "type": "boolean",
            "default": false,
            "description": "人脸增强（GFPGAN）"
          }
        },
        
        "output": {
          "type": "image",
          "format": "png",
          "resolution": "input * scale"
        }
      },
      
      "clarity-upscaler": {
        "id": "clarity-upscaler",
        "name": "Clarity Upscaler",
        "description": "清晰度增强 + 放大",
        "provider": "replicate",
        
        "performance": {
          "speed": "slow",
          "quality": "highest",
          "cost": 0.01,
          "avgTime": 30
        },
        
        "inputParams": {
          "image": { "type": "file", "required": true },
          "scale_factor": {
            "type": "float",
            "default": 2,
            "range": [1, 4]
          },
          "resemblance": {
            "type": "float",
            "default": 0.6,
            "range": [0, 1],
            "description": "与原图相似度"
          },
          "creativity": {
            "type": "float",
            "default": 0.35,
            "range": [0, 1],
            "description": "创意程度"
          }
        }
      }
    },
    
    // ==================== 图像编辑模型 ====================
    "editing": {
      
      "flux-fill": {
        "id": "flux-fill",
        "name": "FLUX Fill (Inpainting)",
        "description": "智能填充/修补",
        "provider": "replicate",
        
        "inputParams": {
          "image": { "type": "file", "required": true },
          "mask": { "type": "file", "required": true },
          "prompt": { "type": "string", "required": true }
        }
      },
      
      "gpt-image": {
        "id": "gpt-image",
        "name": "GPT Image (DALL-E 3)",
        "description": "OpenAI 图像编辑",
        "provider": "openai",
        
        "inputParams": {
          "image": { "type": "file", "required": true },
          "prompt": { "type": "string", "required": true },
          "size": {
            "type": "string",
            "options": ["1024x1024", "1792x1024", "1024x1792"]
          }
        }
      }
    },
    
    // ==================== 图像生成模型 ====================
    "generation": {
      
      "flux-schnell": {
        "id": "flux-schnell",
        "name": "FLUX Schnell",
        "description": "快速文生图",
        "provider": "replicate",
        
        "performance": {
          "speed": "fast",
          "quality": "high",
          "cost": 0.003,
          "avgTime": 3
        },
        
        "inputParams": {
          "prompt": { "type": "string", "required": true },
          "width": { "type": "integer", "default": 1024 },
          "height": { "type": "integer", "default": 1024 },
          "num_inference_steps": {
            "type": "integer",
            "default": 4,
            "range": [1, 50]
          }
        }
      },
      
      "nano-banana-pro": {
        "id": "nano-banana-pro",
        "name": "Nano Banana Pro (Gemini 3)",
        "description": "Google 高质量图像生成",
        "provider": "google",
        
        "inputParams": {
          "prompt": { "type": "string", "required": true },
          "input_image": { "type": "file", "required": false },
          "resolution": {
            "type": "string",
            "default": "1K",
            "options": ["1K", "2K", "4K"]
          }
        }
      }
    }
  },
  
  // ==================== 模型选择策略 ====================
  "modelSelection": {
    "extraction": {
      "default": "birefnet",
      "rules": [
        {
          "condition": "target == 'head'",
          "recommended": "sam2",
          "reason": "SAM2 支持精确的部位分割"
        },
        {
          "condition": "needsSpeed == true",
          "recommended": "rembg",
          "reason": "本地运行，速度最快"
        },
        {
          "condition": "hasFur == true",
          "recommended": "birefnet",
          "reason": "BiRefNet 对毛发边缘处理最好"
        },
        {
          "condition": "budget == 'low'",
          "recommended": "rembg",
          "reason": "免费本地模型"
        }
      ],
      "fallbackChain": ["birefnet", "rembg", "isnet"]
    },
    
    "enhancement": {
      "default": "real-esrgan",
      "rules": [
        {
          "condition": "inputResolution < 512",
          "recommended": "real-esrgan",
          "params": { "scale": 4 }
        },
        {
          "condition": "needsDetailRecovery == true",
          "recommended": "clarity-upscaler"
        }
      ]
    }
  }
}
```

### 十二、Agent 决策参考信息

> **重要**: 以下信息仅供 Agent 参考，Agent 自主决定使用什么工具、什么参数。

> 模板不硬编码 Skill 调用，Agent 根据目标和约束自行判断最佳方案。

```json
{
  "agentGuidance": {
    
    // ==================== 核心原则 ====================
    "principles": {
      "goal": "让输出图片与参考图效果一致",
      "approach": "Agent 自主决策，模板只提供参考和约束",
      "flexibility": "参数都是参考值，Agent 可根据实际情况调整"
    },
    
    // ==================== 目标定义 ====================
    "objectives": {
      "primary": "输出图片与参考图视觉效果一致",
      "secondary": [
        "主体位置合理（在安全区域内）",
        "主体大小合适（不过大不过小）",
        "多主体时视觉平衡",
        "文字清晰可读",
        "整体构图美观"
      ]
    },
    
    // ==================== 约束条件（硬性边界）====================
    "constraints": {
      "position": {
        "description": "主体位置的允许范围",
        "source": "subjectPlacements.layouts.{mode}.slots[].position.range",
        "enforcement": "Agent 决定的位置必须在此范围内"
      },
      "scale": {
        "description": "主体大小的允许范围",
        "source": "subjectPlacements.layouts.{mode}.slots[].scale.range",
        "enforcement": "Agent 决定的大小必须在此范围内"
      },
      "safeArea": {
        "description": "画布安全区域",
        "source": "canvas.safeArea",
        "enforcement": "主体不应超出安全区域"
      },
      "validation": {
        "description": "验证规则",
        "source": "validation.*",
        "enforcement": "结果必须通过验证规则"
      }
    },
    
    // ==================== 参考信息（软性建议）====================
    "references": {
      "defaultPosition": {
        "description": "建议的默认位置",
        "source": "subjectPlacements.layouts.{mode}.slots[].position.default",
        "usage": "Agent 可作为起点，根据实际图片调整"
      },
      "defaultScale": {
        "description": "建议的默认大小",
        "source": "subjectPlacements.layouts.{mode}.slots[].scale.default",
        "usage": "Agent 可作为起点，根据实际图片调整"
      },
      "extractionHints": {
        "description": "抠图的参考配置",
        "source": "subjectPlacements.layouts.{mode}.slots[].extraction",
        "usage": "Agent 参考，但自行决定用什么模型和参数"
      },
      "referenceImages": {
        "description": "目标效果参考图",
        "source": "references",
        "usage": "Agent 对比最终结果，判断是否达到预期效果"
      }
    },
    
    // ==================== 可用资源 ====================
    "availableResources": {
      "layers": {
        "description": "模板中的图层",
        "source": "layers[]",
        "includes": ["背景图", "前景图", "装饰元素", "文字图层"]
      },
      "assets": {
        "description": "素材文件",
        "source": "layers[].asset.filename",
        "location": "素材/ 目录"
      },
      "fonts": {
        "description": "可用字体",
        "source": "全局 fonts.json 或 textElements[].style.fontFamily"
      },
      "textContent": {
        "description": "文字内容配置",
        "source": "textElements",
        "includes": ["圆形文字", "普通文字"]
      }
    },
    
    // ==================== 处理流程参考 ====================
    "suggestedWorkflow": {
      "description": "建议的处理流程，Agent 可自行调整",
      "steps": [
        {
          "name": "接收并理解输入",
          "tasks": [
            "接收用户上传的图片",
            "确定主体数量",
            "选择对应的布局预设"
          ]
        },
        {
          "name": "主体处理",
          "tasks": [
            "移除背景/抠图（Agent 决定用什么方法）",
            "Agent 根据图片特点决定：抠头/全身/自动",
            "Agent 根据图片质量决定：是否需要增强"
          ]
        },
        {
          "name": "布局计算",
          "tasks": [
            "计算主体的视觉中心",
            "参考默认位置，根据实际图片调整",
            "参考默认大小，根据视觉面积调整",
            "多主体时进行视觉平衡"
          ]
        },
        {
          "name": "合成输出",
          "tasks": [
            "按图层顺序合成",
            "渲染文字（如有）",
            "输出最终图片"
          ]
        },
        {
          "name": "验证与调整",
          "tasks": [
            "对比参考图检查效果",
            "如不满意，Agent 自行调整参数重试",
            "记录版本历史"
          ]
        }
      ]
    },
    
    // ==================== 决策自由度 ====================
    "agentAutonomy": {
      "fullControl": [
        "选择使用什么 Skill",
        "选择使用什么模型",
        "决定具体参数值",
        "决定处理步骤顺序",
        "决定是否需要重试",
        "决定如何调整以达到目标"
      ],
      "mustRespect": [
        "约束范围（position.range, scale.range）",
        "验证规则（validation.*）",
        "安全区域（canvas.safeArea）",
        "目标效果（与参考图一致）"
      ],
      "canIgnore": [
        "默认值（仅供参考）",
        "建议的处理流程（可自行优化）",
        "建议的模型选择（Agent 自主判断）"
      ]
    },
    
    // ==================== 用户调整响应 ====================
    "userAdjustmentHandling": {
      "description": "当用户要求调整时，Agent 如何响应",
      
      "intentExamples": {
        "位置调整": {
          "keywords": ["往左", "往右", "往上", "往下", "居中", "靠边"],
          "agentAction": "理解用户意图，在约束范围内调整位置"
        },
        "大小调整": {
          "keywords": ["大一点", "小一点", "放大", "缩小"],
          "agentAction": "理解用户意图，在约束范围内调整大小"
        },
        "文字调整": {
          "keywords": ["文字大一点", "换个颜色", "改成xxx"],
          "agentAction": "理解用户意图，调整文字样式或内容"
        },
        "效果调整": {
          "keywords": ["亮一点", "暗一点", "清晰一点"],
          "agentAction": "理解用户意图，应用相应的图像处理"
        }
      },
      
      "adjustmentPrinciples": [
        "理解用户的真实意图，不是机械执行",
        "调整后仍需满足约束条件",
        "调整幅度由 Agent 根据上下文判断",
        "可以建议用户更好的调整方案"
      ]
    }
  }
}
```

### 十三、参考图使用说明

```json
{
  "referenceImageUsage": {
    "purpose": "参考图是 Agent 判断输出效果的依据",
    
    "howToUse": {
      "step1": "Agent 完成处理后，对比参考图",
      "step2": "判断位置、大小、整体效果是否接近",
      "step3": "如差异较大，Agent 自行调整参数重试",
      "step4": "达到满意效果后输出"
    },
    
    "comparisonAspects": [
      {
        "aspect": "主体位置",
        "referencePoint": "参考图中主体的相对位置",
        "tolerance": "大致相同即可，不需要像素级精确"
      },
      {
        "aspect": "主体大小",
        "referencePoint": "参考图中主体占画面的比例",
        "tolerance": "视觉上协调即可"
      },
      {
        "aspect": "整体构图",
        "referencePoint": "参考图的整体视觉效果",
        "tolerance": "风格一致、视觉和谐"
      }
    ],
    
    "notRequired": [
      "像素级完全一致",
      "主体姿态一致（不同输入图片姿态不同）",
      "精确的数值匹配"
    ],
    
    "required": [
      "整体风格与参考图一致",
      "主体在合理的位置和大小",
      "构图美观、视觉平衡"
    ]
  }
}
```

### 十四、数据结构说明

> Agent 需要理解的数据结构，用于读取模板信息

```json
{
  "dataStructureGuide": {
    
    "whereToFind": {
      "canvasSize": "canvas.width, canvas.height",
      "canvasShape": "canvas.shape.type",
      "safeArea": "canvas.safeArea",
      
      "backgroundLayers": "layers[] where semantic='background'",
      "foregroundLayers": "layers[] where semantic='foreground'",
      "subjectTargetLayer": "layerSemantics.subjectTarget",
      
      "layoutForSubjectCount": "subjectPlacements.layouts['{count}']",
      "positionDefault": "...slots[{index}].position.default",
      "positionRange": "...slots[{index}].position.range",
      "scaleDefault": "...slots[{index}].scale.default",
      "scaleRange": "...slots[{index}].scale.range",
      
      "circularText": "textElements.circularTexts[]",
      "normalText": "textElements.normalTexts[]",
      
      "referenceImage": "references['{count}'].filename",
      
      "validationRules": "validation.*"
    },
    
    "commonOperations": {
      "getLayoutForSingle": "subjectPlacements.layouts['1']",
      "getLayoutForDouble": "subjectPlacements.layouts['2']",
      "getFirstSlotPosition": "...layouts['{count}'].slots[0].position",
      "getReferenceImagePath": "references['{count}'].filename"
    }
  }
}
```

### 十五、导出元信息

```json
{
  "_exportInfo": {
    "exportedAt": "2026-02-05T06:40:40.678Z",
    "version": "4.0",
    "exportTool": "DesignEditor",
    "exportToolVersion": "1.2.3",
    "schema": "auto-design-template-v2",
    "pipelineVersion": "1.0"
  }
}
```

---

## 必需/推荐参数汇总

### 必需参数（缺失会导致无法使用）

**基础信息**

- `id` - 模板唯一标识
- `name` - 模板名称
- `aliases` - 别名列表（用于搜索匹配）
- `description` - 模板描述
- `tags` - 标签列表

**画布配置**

- `canvas.width/height` - 画布尺寸
- `canvas.shape.type` - 画布形状 (rectangle/circle/rounded/custom)
- `canvas.backgroundColor` - 背景色
- `canvas.safeArea` - 安全区域

**图层配置**

- `layers[]` - 图层列表（至少一个）
- `layerSemantics` - 图层语义映射

**主体放置**

- `subjectPlacements.supportedCounts` - 支持的主体数量
- `subjectPlacements.layouts` - 布局预设（至少一种）
- `subjectPlacements.layouts.*.slots[].position.default` - 默认位置
- `subjectPlacements.layouts.*.slots[].position.range` - 位置允许范围
- `subjectPlacements.layouts.*.slots[].scale.default` - 默认缩放
- `subjectPlacements.layouts.*.slots[].scale.range` - 缩放允许范围
- `subjectPlacements.layouts.*.slots[].extraction` - 抠图配置

**处理流程**

- `pipeline.steps` - 处理步骤定义
- `pipeline.steps[].config` - 每步的配置参数

**文字配置**

- `textElements.circularTexts[]` - 圆形文字配置
- `textElements.normalTexts[]` - 普通文字配置

**归一化配置**

- `normalization.enabled` - 是否启用
- `normalization.visualArea` - 视觉面积归一化参数

**验证规则**

- `validation.input` - 输入验证
- `validation.extraction` - 抠图验证
- `validation.placement` - 放置验证
- `validation.autoFix` - 自动修复规则

**调整映射**

- `intentMapping` - 用户指令到参数的映射

**参考图**

- `references` - 各主体数量的参考效果图

### 推荐参数（增强效果）

- `version` - 版本号
- `templateMeta.category` - 模板类别
- `templateMeta.targetProduct` - 目标产品
- `pipeline.variants` - 流程变体（快速/高质量）
- `pipeline.errorHandling` - 错误处理策略
- `modelRegistry` - 模型注册表
- `modelSelection` - 模型选择策略
- `intentMapping.synonyms` - 同义词映射

### 可选参数（特殊场景）

- `sourceTemplateId` - 来源模板ID（复制时用）
- `createdAt/updatedAt` - 时间戳
- `canvas.border` - 画布边框配置
- `pipeline.dependencies` - 步骤依赖关系（复杂流程用）

---

## 内部规范关联

| 文档 | 用途 | 命名风格 |
|------|------|---------|
| **EXPORT_SPECIFICATION.md**（本文档） | 指导外部导出系统 | 示例含 camelCase，实际导出用 snake_case |
| **TEMPLATE_STRUCTURE.md** | 内部模板结构规范 | snake_case |
| **template_reference_example/config.json** | 基础共享配置参考实现 | snake_case |
| **template_reference_example/variants/*.json** | 按主体数量的变体配置 | snake_case |
| **_schema.json** | JSON Schema 验证 | snake_case |

> 创建新模板时，以 `template_reference_example/` 为起点复制修改。共享设置放 config.json，每个主体数量的差异化配置放 variants/ 目录。