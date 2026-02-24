---
name: layer-composition
description: |
  将抠图结果合成到模板背景上，支持多主体布局和高级变换。
  支持 rotation、flip、opacity、z_index 等高级变换。
  **模板 config 驱动**：传 --template + --mode 时，从 config 读取背景/画布/fit，并自动叠 frame 与 decorations。
  分析模式（--analyze）帮助 Agent 判断合适的 scale 值。
  Use after extraction, before text layout.
compatibility: Python 3.9+, Pillow
metadata:
  layer: capability
  version: "2.4"
  author: auto-design
---

# Layer Composition

将抠图结果合成到模板背景上，支持多主体布局和高级变换。**推荐**：通过编排器 `--step compose` 调用时，会传 `--template` 与 `--mode`，合成将完全按模板 config 执行（背景、画布、frame、装饰）。

## 能力

- 将主体放置到背景上
- 多主体布局（双宠物等）
- 调整主体大小、位置
- 高级变换：旋转、翻转、透明度
- 图层顺序控制
- 约束验证（scale_range、anchor_bounds）
- **主体分析**：分析主体形状，推荐合适的 scale 值
- **按 config 叠图**：背景路径、画布尺寸、fit、frame、decorations 均从 `config.json` + `variants/{mode}.json` 读取并应用

---

## ⚠️ Agent 必读：合成前先分析主体

**问题**：模板中的 `scale: 0.62` 是针对圆润形状的主体设计的。如果主体是竖长形状（如有尖耳朵的猫），使用相同的 scale 会导致主体超出安全区域，被文字遮挡。

**解决方案**：合成前先运行 `--analyze` 分析主体，获取建议的 scale 值。

### 分析主体（推荐流程第一步）

```bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects D:\path\to\subject.png \
  --background D:\path\to\background.png \
  --analyze \
  --safe-area 0.65
```

**返回示例：**

```json
{
  "status": "analysis",
  "subjects": [{
    "content_size": [1463, 1412],
    "aspect_ratio": 1.036,
    "shape_type": "square",
    "recommended_scale": 0.585,
    "max_safe_scale": 0.650,
    "analysis": "内容尺寸: 1463x1412px | 形状类型: square | 建议scale: 0.585"
  }],
  "agent_guidance": {
    "使用建议": "根据 recommended_scale 值设置 --scales 参数"
  }
}
```

**Agent 决策流程：**

1. 运行 `--analyze` 获取主体分析
2. 查看 `shape_type`：
   - `tall`（竖长）：使用 `recommended_scale` 或更小
   - `square`（方形）：使用 `recommended_scale`
   - `wide`（扁平）：可以使用稍大的值
3. 用分析得到的 scale 值执行合成

---

## 调用方式

### 基础合成

```bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects D:\path\to\subject_a.png D:\path\to\subject_b.png \
  --background D:\path\to\background.png \
  --scales 0.3 0.35 \
  --anchors 0.35,0.5 0.65,0.5 \
  --output-dir D:\path\to\output\
```

### 带高级变换

```bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects D:\path\to\subject_a.png D:\path\to\subject_b.png \
  --background D:\path\to\background.png \
  --scales 0.3 0.35 \
  --anchors 0.35,0.5 0.65,0.5 \
  --rotations -5 10 \
  --flips none h \
  --opacities 1.0 0.95 \
  --z-indices 3 4 \
  --output-dir D:\path\to\output\
```

### 使用模板 config 驱动（推荐，编排器默认方式）

传 `--template` + `--mode` 时可不传 `--background`，背景/画布/fit/frame/装饰均从 config 读取：

```bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --template snack_circle \
  --mode single \
  --subjects D:\path\to\subject.png \
  --scales 0.55 \
  --anchors 0.5,0.46 \
  --output-dir D:\path\to\output\
```

- **背景**：`config.layers.background.path`（相对模板目录）
- **画布**：`config.canvas.width/height`，**fit**：`config.layers.background.fit`
- **主体布局**：未传 `--scales`/`--anchors` 时从 `config.layout.subjects`（variant）补全
- **frame**：`config.layers.frame`（path、anchor、scale、enabled），自动适应画布尺寸
- **decorations**：`config.layers.decorations[]`（path、anchor、scale、rotation、opacity、z_index、enabled）

### 带背景覆盖的模板模式

若同时传 `--background` 与 `--template`/`--mode`，背景图以命令行为准，画布/frame/装饰仍从 config 读取。

```bash
python .cursor/skills/layer-composition/scripts/compose.py \
  --subjects D:\path\to\subject.png \
  --background D:\path\to\custom_bg.png \
  --template fresh_blue_pink \
  --mode single \
  --use-template-config \
  --output-dir D:\path\to\output\
```

## 参数

### 基础参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| --subjects | list | 是 | 主体图片路径列表 |
| --background | str | 否* | 背景图片路径（*与 --template+--mode 二选一：有模板时可不传，从 config 读） |
| --scales | list | 否 | 各主体缩放比例 (0-1)；未传且用模板时从 config.layout.subjects 补全 |
| --anchors | list | 否 | 各主体锚点位置 "x,y"；未传且用模板时从 config.layout.subjects 补全 |
| --output | str | 否 | 输出路径（单文件） |
| --output-dir | str | 否 | 输出目录 |

### 高级变换参数

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| --rotations | list | [0, ...] | 各主体旋转角度（度），正值顺时针 |
| --flips | list | ["none", ...] | 翻转：h(水平), v(垂直), hv(双向), none |
| --opacities | list | [1.0, ...] | 各主体透明度 (0-1) |
| --z-indices | list | [0, 1, ...] | 图层顺序，数值越大越靠上 |
| --canvas-size | [W, H] | 原图尺寸 | 目标画布尺寸 |
| --fit | str | "none" | 背景适应模式：cover/contain/none |

### 模板参数

| 参数 | 类型 | 说明 |
|-----|------|------|
| --template | str | 模板 ID；与 --mode 同时传入时从 config 读背景/画布/frame/decorations |
| --mode | str | 变体模式：single/double/triple，对应 variants/{mode}.json |
| --use-template-config | bool | 主体 scale 等严格按模板配置（跳过视觉面积归一化） |

### 分析参数

| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| --analyze | flag | - | 分析模式，输出主体特征和建议 scale，不执行合成 |
| --safe-area | float | 0.65 | 安全区域占画布短边的比例（主体应在此范围内） |

## 返回值

```json
{
  "status": "success",
  "output": "D:\\path\\to\\output\\compose_001.png",
  "subjects_placed": 2,
  "canvas_size": [1024, 1024]
}
```

## 约束验证

### scale_range 验证

如果 scale 超出模板定义的范围，自动 clamp 到范围内并输出警告。

```json
{
  "scale_range": [0.35, 0.55]
}
```

### anchor_bounds 验证

如果 anchor 超出模板定义的范围，自动 clamp 到范围内并输出警告。

```json
{
  "anchor_bounds": {
    "x": [0.30, 0.70],
    "y": [0.42, 0.62]
  }
}
```

## 按 config 叠 frame 与 decorations

当传入 `--template` 与 `--mode` 时，合成在「背景 + 主体」之后会按 `config.layers` 自动叠：

1. **decorations**：按 `layers.decorations[]` 中 `enabled=true` 的项，依 `z_index` 叠放；每项支持 path、anchor、scale、rotation、opacity。
2. **frame**：若 `layers.frame.enabled` 且存在 path，叠放框层；若尺寸大于画布会自动缩放以适应。

图层顺序与模板参考图、config 定义一致，便于与参考图对比检查。

## 注意事项

- 输出为 PNG 格式
- 支持透明背景
- 自动计算视觉中心进行对齐
- z_index 控制图层顺序（数值越大越靠上）
- rotation 使用 PIL 的 rotate 方法，expand=True 防止裁剪
- 输出命名遵循 NAMING_SPEC v2.0：`compose_{NNN}.png`
- 推荐通过编排器 `--step compose` 调用，会自动传 `--template`/`--mode`，实现 config 驱动合成
