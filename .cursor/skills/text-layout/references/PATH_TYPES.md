# 路径类型详解

本文档说明 text-layout 支持的曲线路径类型。

> **技术栈**：Python 3.9+，使用 `path_text.py` 脚本渲染。

---

## 圆形路径 (circular)

文字沿完整圆形排列，适合徽章、印章、头像环绕效果。

### SVG 路径原理

```svg
<path d="M cx,cy-r a r,r 0 1,1 0,2r a r,r 0 1,1 0,-2r"/>
```

### 参数

| 参数 | 说明 | 默认值 |
|-----|------|-------|
| radius | 圆形半径（百分比，相对画布短边） | 80 |
| radiusInPixels | 半径像素值（优先使用） | - |
| direction | clockwise / counterclockwise | clockwise |
| startAngle | 起始角度（度） | 0 |
| groupCount | 组数量（null=自动填满360度） | null |
| groupSpacing | 组间距（度） | 20 |
| charSpacing | 字符间距（度） | 5 |
| autoAdjust | 自动调整间距填满圆环 | false |

### 示例效果

```
        小 满
      满       小
    小           满
    满           小
      小       满
        满 小
```

### 调用示例

创建配置文件 `circle_config.json`：

```json
{
  "text": "小满 小满 小满 小满",
  "inputImage": "background.png",
  "outputPath": "output.png",
  "pathType": "circular",
  "radius": 80,
  "direction": "clockwise",
  "groupCount": null,
  "groupSpacing": 15,
  "charSpacing": 4,
  "fontSize": 48,
  "fontFamily": "templates/fonts/AaHuanLeBao-2.ttf",
  "color": "#fdc4ca"
}
```

执行：

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config circle_config.json
```

---

## 弧形路径 (arc)

文字沿弧形排列，适合标题、顶部装饰。

### SVG 路径原理

使用二次贝塞尔曲线：

```svg
<path d="M x1,y1 Q cx,cy x2,y2"/>
```

### 参数

| 参数 | 说明 | 默认值 |
|-----|------|-------|
| pathRadius | 弧形半径（像素） | 100 |
| pathAngle | 弧形角度（正值上弧，负值下弧） | 0 |
| pathCharSpacing | 字符间距 | 0 |

### 方向控制

| pathAngle 值 | 效果 |
|-------------|------|
| 正值（如 180） | 文字沿上弧排列（拱形朝上） |
| 负值（如 -180） | 文字沿下弧排列（拱形朝下） |

### 示例效果

```
         YOUR TEXT
      /             \
     /               \
```

### 调用示例

创建配置文件 `arc_config.json`：

```json
{
  "text": "LOVE YOU FOREVER",
  "inputImage": "background.png",
  "outputPath": "output.png",
  "pathType": "arc",
  "pathRadius": 420,
  "pathAngle": 140,
  "pathCharSpacing": 2,
  "fontSize": 56,
  "color": "#FFFFFF",
  "strokeColor": "#FF69B4",
  "strokeWidth": 2
}
```

执行：

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config arc_config.json
```

---

## 波浪路径 (wave)

文字沿波浪曲线排列，适合活泼风格。

### SVG 路径原理

使用正弦曲线：

```svg
<path d="M 0,cy Q midX,cy±h endX,cy Q ..."/>
```

### 参数

| 参数 | 说明 | 默认值 |
|-----|------|-------|
| waveAmplitude | 波浪振幅（像素） | 10 |
| waveFrequency | 波浪频率（完整波形数量） | 2 |
| pathCharSpacing | 字符间距 | 0 |

### 示例效果

```
    H a p p y
  /           \       /
 /             \ B i /
                \   /
                 r t h d a y
```

### 调用示例

创建配置文件 `wave_config.json`：

```json
{
  "text": "Happy Birthday",
  "inputImage": "background.png",
  "outputPath": "output.png",
  "pathType": "wave",
  "waveAmplitude": 30,
  "waveFrequency": 2,
  "pathCharSpacing": 5,
  "fontSize": 48,
  "color": "#FF6B6B"
}
```

执行：

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config wave_config.json
```

---

## 直线路径 (line/straight)

普通直线文字，默认类型。

### 调用示例

创建配置文件 `line_config.json`：

```json
{
  "text": "Hello World",
  "inputImage": "background.png",
  "outputPath": "output.png",
  "pathType": "line",
  "fontSize": 48,
  "color": "#333333",
  "offsetX": 100,
  "offsetY": 200
}
```

执行：

```bash
python .cursor/skills/text-layout/scripts/path_text.py --config line_config.json
```

---

## 自定义路径

如需自定义路径，可直接编辑 SVG 模板文件：

```
.cursor/skills/text-layout/scripts/templates/
├── circle.svg
├── arc.svg
└── wave.svg
```

### SVG textPath 语法

```xml
<defs>
  <path id="myPath" d="M 0,100 C 100,0 200,200 300,100" fill="none"/>
</defs>
<text>
  <textPath href="#myPath">Your text here</textPath>
</text>
```

支持的 SVG 路径命令：
- M/m - 移动到
- L/l - 直线到
- H/h - 水平线
- V/v - 垂直线
- C/c - 三次贝塞尔曲线
- Q/q - 二次贝塞尔曲线
- A/a - 椭圆弧
- Z/z - 闭合路径

---

## 完整参数参考

详见 [SKILL.md](../SKILL.md) 和 [TEXT_PARAMS.md](./TEXT_PARAMS.md)。
