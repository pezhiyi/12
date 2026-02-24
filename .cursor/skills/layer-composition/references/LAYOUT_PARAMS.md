# 布局参数说明

本文档详细说明图层合成的布局参数。

## 核心参数

### Scale（缩放比例）

控制主体在画布上的相对大小。

| 参数 | 范围 | 说明 |
|-----|------|-----|
| scale | 0.1 ~ 1.0 | 主体相对于背景的缩放比例 |

**计算方式**：
```python
target_size = background_size * scale
```

### Anchor（锚点）

控制主体在画布上的位置，使用归一化坐标。

| 参数 | 范围 | 说明 |
|-----|------|-----|
| anchor_x | 0.0 ~ 1.0 | 水平位置，0 = 左，1 = 右 |
| anchor_y | 0.0 ~ 1.0 | 垂直位置，0 = 上，1 = 下 |

**计算方式**：
```python
position_x = background_width * anchor_x - subject_width / 2
position_y = background_height * anchor_y - subject_height / 2
```

## 多主体布局

### 双主体默认布局

| 主体 | Scale | Anchor |
|-----|-------|--------|
| subject_a | 0.28 | [0.36, 0.50] |
| subject_b | 0.32 | [0.64, 0.50] |

### 三主体默认布局

| 主体 | Scale | Anchor |
|-----|-------|--------|
| subject_a | 0.25 | [0.25, 0.50] |
| subject_b | 0.28 | [0.50, 0.45] |
| subject_c | 0.25 | [0.75, 0.50] |

## 视觉面积归一化

### 目的

确保不同尺寸的主体在视觉上保持平衡。

### 算法

```python
def normalize_visual_areas(subjects):
    # 计算各主体视觉面积
    areas = [calculate_visual_area(s) for s in subjects]
    
    # 计算平均面积
    avg_area = sum(areas) / len(areas)
    
    # 计算调整系数
    factors = []
    for area in areas:
        factor = sqrt(avg_area / area)
        factor = clamp(factor, 0.75, 1.25)  # 限制范围
        factors.append(factor)
    
    return factors
```

### 参数约束

| 参数 | 范围 | 说明 |
|-----|------|-----|
| factor_clamp | (0.75, 1.25) | 调整系数范围 |
| scale_clamp | (0.65, 1.0) | 最终 scale 范围 |

## 圆形模板特殊处理

圆形模板需要更严格的约束，确保主体在可见区域内。

### 约束范围

| 参数 | 圆形模板值 |
|-----|----------|
| anchor_x | 0.30 ~ 0.70 |
| anchor_y | 0.42 ~ 0.62 |
| factor_clamp | (0.80, 1.20) |

### 全局缩放

圆形模板应用全局缩放系数：

```python
global_scale = 0.85  # 整体缩小，防止溢出
```

## 重叠检测

### 检测算法

```python
def check_overlap(subject_a, subject_b):
    # 获取边界框
    box_a = get_bounding_box(subject_a)
    box_b = get_bounding_box(subject_b)
    
    # 计算重叠面积
    overlap_area = calculate_intersection(box_a, box_b)
    
    # 计算重叠比例
    overlap_ratio = overlap_area / min(area(box_a), area(box_b))
    
    return overlap_ratio > 0.1  # 超过 10% 视为重叠
```

### 处理策略

1. 轻微重叠（< 20%）：调整 anchor 分散
2. 严重重叠（>= 20%）：同时减小 scale 和调整 anchor

## Debug 可视化

开启 debug 模式会生成包含以下信息的叠加图：

- 各主体的边界框
- Anchor 点位置
- Scale 值标注
- 安全区域边界
