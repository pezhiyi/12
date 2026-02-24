---
name: text-layout
description: |
  路径文字渲染，按照 TEXT_LAYOUT_SPEC.md 规范实现。
  支持圆形、弧形、波浪、直线四种路径类型。
  中文文字 100% 准确，支持自定义字体库。
  完全兼容 fresh_blue_pink 模板的嵌套配置格式。
  触发词：添加文字、圆形文字、弧形文字、曲线文字、波浪文字。
compatibility: Python 3.9+
metadata:
  layer: capability
  version: "3.2"
  author: auto-design
  updated: "2026-02-07"
  spec: TEXT_LAYOUT_SPEC.md
---

# Text Layout

按照 TEXT_LAYOUT_SPEC.md 规范实现的统一路径文字渲染器。

## 核心能力

- **四种路径类型** - circular、arc、wave、line/straight
- **中文精确** - 基于 PIL，100% 准确
- **自定义字体** - 支持 TTF/OTF
- **完整样式支持** - 描边、阴影、透明度
- **模板配置兼容** - 直接读取 fresh_blue_pink 等模板的嵌套配置
- **auto_adjust** - 自动调整间距填满圆环
- **transform 支持** - scaleX/scaleY/angle 变换

---

## 脚本

### path_text.py

统一路径文字渲染器，必须通过 `--config` 参数传递 JSON 配置文件。

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config config.json
```

---

## 一、圆形文字 (circular)

完整圆环，文字均匀分布，支持自动计算重复次数填满 360 度。

### 核心参数

| 参数 | 类型 | 默认值 | 范围 | 说明 |
|-----|------|--------|------|------|
| text | string | - | - | 文字内容 |
| radius | number | 80 | 30-90 | 半径百分比（相对画布短边） |
| radiusInPixels | number | - | - | 半径像素值（优先使用） |
| groupCount | number | null | 1-30 | 组数量（null=自动计算填满360度） |
| groupSpacing | number | 20 | 0-50 | 组间距（度） |
| charSpacing | number | 5 | 0-15 | 字符间距（度） |
| startAngle | number | 0 | 0-360 | 起始角度（顺时针从12点方向） |
| direction | string | clockwise | - | 环绕方向 clockwise/counterclockwise |
| repeat | boolean | true | - | 是否重复文字填满圆环 |
| separator | string | "" | - | 组间分隔符 |
| **autoAdjust** | boolean | false | - | **自动调整间距以完美填满360度** |

### 位置参数

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| centerX | number | 画布宽度/2 | 圆心 X 坐标 |
| centerY | number | 画布高度/2 | 圆心 Y 坐标 |

### 自动缩放参数（重要）

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| **designCanvasSize** | [W, H] 或 number | - | **模板设计时的画布尺寸**，用于自动缩放 |

> **【Agent 必读】** 模板中的 `fontSize`、`centerX/Y` 等参数通常是针对模板的 `canvas.width/height`（如 1024x1024）设计的。当实际背景图尺寸不同时，必须传入 `designCanvasSize` 参数启用自动缩放，否则文字会偏小或位置错误。
>
> **计算方式**：`实际字号 = 设计字号 × (实际画布短边 / 设计画布短边)`

### 配置示例

```json
{
  "text": "爱我中华",
  "inputImage": "background.png",
  "outputPath": "final.png",
  "pathType": "circular",
  "radius": 80,
  "direction": "clockwise",
  "groupCount": null,
  "groupSpacing": 15,
  "charSpacing": 4,
  "startAngle": 0,
  "fontSize": 62,
  "fontFamily": "templates/fonts/AaHuanLeBao-2.ttf",
  "color": "#fdc4ca",
  "designCanvasSize": [1024, 1024]
}
```

---

## 二、弧形文字 (arc)

部分圆弧排列，通过 `pathAngle` 正负控制弧形朝向。

### 核心参数

| 参数 | 类型 | 默认值 | 范围 | 说明 |
|-----|------|--------|------|------|
| text | string | - | - | 文字内容 |
| pathRadius | number | 100 | 20-500 | 弧形半径（像素） |
| pathAngle | number | 0 | -250~250 | 弧形角度（正值上弧，负值下弧） |
| pathCharSpacing | number | 0 | -50~100 | 字符间距 |

### 方向控制

| pathAngle 值 | 效果 |
|-------------|------|
| 正值（如 180） | 文字沿上弧排列（拱形朝上） |
| 负值（如 -180） | 文字沿下弧排列（拱形朝下） |
| 绝对值越大 | 弧度越弯曲 |
| 绝对值越小 | 弧度越平缓 |

### 配置示例

```json
{
  "text": "LOVE YOU",
  "inputImage": "background.png",
  "outputPath": "final.png",
  "pathType": "arc",
  "pathRadius": 420,
  "pathAngle": 140,
  "pathCharSpacing": 2,
  "fontSize": 56,
  "color": "#FFFFFF",
  "strokeColor": "#FF69B4",
  "strokeWidth": 2,
  "offsetY": -30
}
```

---

## 三、波浪文字 (wave)

正弦曲线路径，呈现活泼、动感的视觉效果。

### 核心参数

| 参数 | 类型 | 默认值 | 范围 | 说明 |
|-----|------|--------|------|------|
| text | string | - | - | 文字内容 |
| waveAmplitude | number | 10 | 2-100 | 波浪振幅（像素，波峰到中线距离） |
| waveFrequency | number | 2 | 0.5-20 | 波浪频率（完整波形数量） |
| pathCharSpacing | number | 0 | -50~100 | 字符间距 |

### 配置示例

```json
{
  "text": "Happy Birthday",
  "inputImage": "background.png",
  "outputPath": "final.png",
  "pathType": "wave",
  "waveAmplitude": 25,
  "waveFrequency": 3,
  "pathCharSpacing": 2,
  "fontSize": 36,
  "color": "#FFD700",
  "strokeColor": "#FFA500",
  "strokeWidth": 1,
  "offsetY": 80
}
```

---

## 四、直线文字 (straight/line)

普通水平排列文字，使用原生绘制。

### 核心参数

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| text | string | - | 文字内容 |
| left / x | number | 画布中心 | X 坐标 |
| top / y | number | 画布中心 | Y 坐标 |
| charSpacing | number | 30 | 字间距 |
| textAlign | string | left | 对齐方式 left/center/right |

### 配置示例

```json
{
  "text": "2026.02.07",
  "inputImage": "background.png",
  "outputPath": "final.png",
  "pathType": "line",
  "left": 512,
  "top": 800,
  "fontSize": 24,
  "fontFamily": "Arial",
  "color": "#888888",
  "charSpacing": 2,
  "textAlign": "center"
}
```

---

## 五、通用样式参数

所有文字类型共享以下样式参数。

### 字体样式

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| fontSize | number | 24 | 字体大小（像素） |
| fontFamily | string | - | 字体名称或 TTF 文件路径 |
| color / fill / textColor | hex | #333333 | 文字颜色 |

### 描边效果

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| stroke / strokeColor | hex | "" | 描边颜色（空=无描边） |
| strokeWidth | number | 0 | 描边宽度（像素） |

### 阴影效果

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| shadowColor | hex | "" | 阴影颜色 |
| shadowBlur | number | 0 | 阴影模糊度 |
| shadowOffsetX | number | 0 | 阴影 X 偏移 |
| shadowOffsetY | number | 0 | 阴影 Y 偏移 |

### 位置偏移

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| offsetX | number | 0 | X 偏移量 |
| offsetY | number | 0 | Y 偏移量 |

---

## 六、模板嵌套配置支持

path_text.py 通过 `_normalize_config()` 方法自动处理模板嵌套格式：

### 支持的嵌套结构

```json
{
  "text": {
    "default": "示例文字",     // → text
    "repeat": true,           // → repeat
    "separator": "",          // → separator
    "group_count": 6          // → groupCount
  },
  "style": {
    "font": "Aa HuanLe Bao",  // → fontFamily
    "font_size": 62,          // → fontSize
    "color": "#fdc4ca",       // → color
    "stroke_color": "",       // → strokeColor
    "stroke_width": 0         // → strokeWidth
  },
  "path": {
    "type": "circular",       // → pathType
    "radius": 409.6,          // → radius
    "radius_percent": 80,     // → radiusPercent
    "group_count": 6,         // → groupCount
    "group_spacing": 15,      // → groupSpacing
    "char_spacing": 4,        // → charSpacing
    "auto_adjust": true       // → autoAdjust
  },
  "position": {
    "center_x": 512,          // → centerX
    "center_y": 512           // → centerY
  },
  "transform": {
    "scaleX": 1,              // → scaleX (渲染后应用)
    "scaleY": 1,              // → scaleY (渲染后应用)
    "angle": 0                // → rotation (渲染后应用)
  }
}
```

### auto_adjust 工作原理

当 `auto_adjust=true` 时：

1. 计算一组文字的基础角度（不含间距）
2. 计算需要的总组数以填满 360 度
3. 自动调整 `group_spacing` 使文字恰好填满圆环
4. 如果 `group_spacing` 变为负数，自动减小 `char_spacing`

```
输出示例：
Auto-adjust enabled: group_spacing 15° -> 12.35°, char_spacing 4° -> 4°
```

---

## 七、transform 支持

path_text.py 支持 Fabric.js 兼容的 transform 参数：

| 参数 | 默认值 | 说明 |
|-----|--------|------|
| scaleX | 1 | X 轴缩放（渲染后应用） |
| scaleY | 1 | Y 轴缩放（渲染后应用） |
| angle | 0 | 旋转角度（渲染后应用） |
| originX | "center" | 变换原点 X |
| originY | "center" | 变换原点 Y |

> **注意**：当前实现中，rotation 会应用到整个图像。scaleX/scaleY 记录但不应用（需要独立文字层实现）。

---

## 八、与 orchestrate.py 集成

`orchestrate.py` 根据模板 `text.headers[].type` 自动选择渲染器：

| type | 调用 |
|------|------|
| circular | path_text.py --pathType circular |
| arc | path_text.py --pathType arc |
| wave | path_text.py --pathType wave |
| line / straight | path_text.py --pathType line |

### 模板配置映射

| 模板字段 | 配置 key |
|---------|---------|
| path.type | pathType |
| path.radius | radius |
| path.radius_pixels | radiusInPixels |
| path.direction | direction |
| path.group_count | groupCount |
| path.group_spacing | groupSpacing |
| path.char_spacing | charSpacing |
| path.start_angle | startAngle |
| path.arc_angle | pathAngle |
| path.amplitude | waveAmplitude |
| path.frequency | waveFrequency |
| style.font_size | fontSize |
| style.font | fontFamily |
| style.color | color |
| style.stroke_color | strokeColor |
| style.stroke_width | strokeWidth |
| position.center_x | centerX |
| position.center_y | centerY |
| transform.offset_x | offsetX |
| transform.offset_y | offsetY |

---

## 九、字体配置

### 字体目录

默认字体路径：`templates/fonts/`

支持格式：TTF, OTF, TTC

### 常用字体

| 字体名 | 文件名 | 风格说明 |
|-------|--------|---------|
| Aa HuanLe Bao | AaHuanLeBao-2.ttf | 活泼可爱，适合宠物主题 |
| Microsoft YaHei | msyh.ttc | 微软雅黑，通用中文 |
| SimHei | simhei.ttf | 黑体，醒目标题 |

---

## 十、返回值

```json
{
  "status": "success",
  "output": "final.png",
  "pathType": "circular",
  "charCount": 24,
  "groupCount": 6,
  "totalAngleUsed": 360
}
```
