# 文字参数说明

本文档详细说明 text-layout 的文字渲染参数，与模板配置格式完全对齐。

> **重要**：path_text.py 支持两种配置格式：
> 1. **嵌套格式**（模板配置）：与 `fresh_blue_pink/config.json` 的 `text.headers[]` 完全一致
> 2. **扁平格式**：传统的单层 JSON 配置

---

## 调用方式

```bash
# 通过配置文件调用
python path_text.py --config config.json
```

配置文件结构：

```json
{
  "inputImage": "path/to/background.png",
  "outputPath": "path/to/output.png",
  "text": "要渲染的文字",
  // ... 其他参数
}
```

---

## 完整配置示例（模板嵌套格式）

以下是与 `fresh_blue_pink` 模板完全一致的配置格式：

```json
{
  "inputImage": "composed.png",
  "outputPath": "final.png",
  
  "id": "circular-text-1",
  "name": "圆形文字: 示例文字",
  "type": "circular_path",
  "enabled": true,
  
  "text": {
    "default": "示例文字",
    "placeholder": "输入文字",
    "max_length": 50,
    "repeat": true,
    "separator": "",
    "group_count": 6
  },
  
  "style": {
    "font": "Aa HuanLe Bao",
    "font_size": 62,
    "font_size_range": [12, 72],
    "color": "#fdc4ca",
    "font_weight": "normal",
    "font_style": "normal",
    "stroke_color": "",
    "stroke_width": 0,
    "shadow": null
  },
  
  "path": {
    "type": "circular",
    "radius": 409.6,
    "radius_percent": 80,
    "start_angle": 0,
    "direction": "clockwise",
    "group_count": 6,
    "group_spacing": 15,
    "char_spacing": 4,
    "auto_adjust": true
  },
  
  "position": {
    "center_x": 512,
    "center_y": 512
  },
  
  "transform": {
    "left": 512,
    "top": 512,
    "scaleX": 1,
    "scaleY": 1,
    "angle": 0,
    "originX": "center",
    "originY": "center"
  }
}
```

---

## 配置字段详解

### 1. 基础参数

| 字段 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| inputImage | string | 是 | 背景图片路径 |
| outputPath | string | 是 | 输出图片路径 |
| id | string | 否 | 文字配置唯一标识 |
| type | string | 是 | 路径类型：`circular_path`/`arc`/`wave`/`line` |
| enabled | bool | 否 | 是否启用，默认 true |

### 2. text 对象（文字内容配置）

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| default | string | - | 默认文字内容（**必需**） |
| placeholder | string | - | 占位提示文字 |
| max_length | int | 50 | 最大字符数 |
| repeat | bool | true | 是否重复填充路径 |
| separator | string | "" | 重复时的分隔符 |
| group_count | int | null | 组数量（覆盖 path.group_count） |

> **注意**：当 `text` 为字符串时，直接作为文字内容使用。

### 3. style 对象（样式配置）

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| font | string | "Arial" | 字体名称或路径 |
| font_size | int | 24 | 字体大小（像素） |
| font_size_range | [int, int] | - | 字号范围（编辑器用） |
| color | string | "#333333" | 文字颜色（HEX） |
| font_weight | string | "normal" | 字重：normal/bold |
| font_style | string | "normal" | 字体样式：normal/italic |
| stroke_color | string | "" | 描边颜色 |
| stroke_width | int | 0 | 描边宽度 |
| letter_spacing | int | 0 | 字间距（像素） |
| shadow | object | null | 阴影配置 |

#### shadow 阴影配置

```json
{
  "shadow": {
    "color": "#000000",
    "blur": 4,
    "offset_x": 2,
    "offset_y": 2
  }
}
```

### 4. path 对象（路径配置）

#### 通用字段

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| type | string | "circular" | 路径类型：circular/arc/wave/line |

#### circular 圆形文字

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| radius | float | 350 | 半径（像素）或百分比（30-90） |
| radius_percent | int | 80 | 半径百分比（相对画布短边的 50%） |
| radius_pixels | int | - | 半径像素值（优先级最高） |
| direction | string | "clockwise" | 方向：clockwise/counterclockwise |
| start_angle | int | 0 | 起始角度（度），0 表示 12 点方向 |
| group_count | int | null | 组数量，null=自动计算填满 360 度 |
| group_spacing | int | 20 | 组间距（度） |
| char_spacing | int | 5 | 字符间距（度） |
| auto_adjust | bool | false | 自动调整间距以完美填满 360 度 |

> **auto_adjust 工作原理**：当 `auto_adjust=true` 时，自动调整 `group_spacing` 和 `char_spacing` 使文字恰好填满 360 度。

#### arc 弧形文字

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| radius | float | 100 | 弧形半径（像素） |
| arc_angle | int | 120 | 弧形角度（度），正值上弧，负值下弧 |
| char_spacing | int | 0 | 字符间距 |

#### wave 波浪文字

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| amplitude | int | 10 | 波浪振幅（像素） |
| frequency | int | 2 | 波浪频率（波数） |
| width | int | - | 波浪宽度（像素），null=根据文字自动计算 |

#### line 直线文字

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| （无特殊字段，使用 position 定位） |

### 5. position 对象（位置配置）

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| center_x | int | 画布宽度/2 | 圆心/中心 X 坐标 |
| center_y | int | 画布高度/2 | 圆心/中心 Y 坐标 |
| x | int | - | 直线文字 X 坐标（同 center_x） |
| y | int | - | 直线文字 Y 坐标（同 center_y） |

### 6. transform 对象（变换配置，Fabric.js 兼容）

| 字段 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| left | int | - | X 坐标（像素） |
| top | int | - | Y 坐标（像素） |
| offset_x | int | 0 | X 轴偏移 |
| offset_y | int | 0 | Y 轴偏移 |
| scaleX | float | 1 | X 轴缩放（渲染后应用） |
| scaleY | float | 1 | Y 轴缩放（渲染后应用） |
| angle | float | 0 | 旋转角度（度，渲染后应用） |
| originX | string | "center" | X 轴原点：left/center/right |
| originY | string | "center" | Y 轴原点：top/center/bottom |

---

## 扁平格式配置（向后兼容）

如果不使用嵌套格式，可以使用扁平格式：

```json
{
  "inputImage": "composed.png",
  "outputPath": "final.png",
  "text": "示例文字",
  "pathType": "circular",
  "fontSize": 62,
  "fontFamily": "/path/to/font.ttf",
  "color": "#fdc4ca",
  "radius": 80,
  "direction": "clockwise",
  "groupCount": 6,
  "groupSpacing": 15,
  "charSpacing": 4,
  "startAngle": 0,
  "repeat": true,
  "centerX": 512,
  "centerY": 512
}
```

---

## 字体支持

### 支持的字体格式

- TTF (TrueType Font)
- OTF (OpenType Font)
- TTC (TrueType Collection)

### 字体查找顺序

1. 绝对路径（如果提供）
2. `templates/fonts/` 目录
3. 系统字体目录

### 推荐字体

| 语言 | 推荐字体 | 文件名 |
|-----|---------|--------|
| 中文 | Aa欢乐堡 | AaHuanLeBao-2.ttf |
| 中文 | 微软雅黑 | msyh.ttc |
| 中文 | 黑体 | simhei.ttf |
| 英文 | Happy | happy.ttf |

---

## 版本历史

| 版本 | 日期 | 说明 |
|-----|------|------|
| 1.0 | 2026-02-05 | 初始版本（命令行参数格式） |
| 2.0 | 2026-02-07 | **重写**：改为模板嵌套 JSON 配置格式，与 fresh_blue_pink 模板完全对齐 |
