#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
布局算法模块

多主体自动布局计算
"""

from typing import List, Tuple, Dict, Any
import math


def calculate_layout(
    num_subjects: int,
    canvas_size: Tuple[int, int] = (1024, 1024),
    mode: str = "auto"
) -> Dict[str, Dict[str, Any]]:
    """
    计算多主体布局
    
    Args:
        num_subjects: 主体数量
        canvas_size: 画布尺寸
        mode: 布局模式 (auto/horizontal/vertical/grid)
        
    Returns:
        布局参数字典，键为 subject_a, subject_b 等
    """
    if mode == "auto":
        if num_subjects <= 2:
            mode = "horizontal"
        else:
            mode = "grid"
            
    layouts = {}
    
    if mode == "horizontal":
        # 水平排列
        for i in range(num_subjects):
            suffix = chr(ord('a') + i)
            x = (i + 0.5) / num_subjects
            layouts[f"subject_{suffix}"] = {
                "scale": 0.45 / math.sqrt(num_subjects),
                "anchor": [x, 0.5]
            }
            
    elif mode == "vertical":
        # 垂直排列
        for i in range(num_subjects):
            suffix = chr(ord('a') + i)
            y = (i + 0.5) / num_subjects
            layouts[f"subject_{suffix}"] = {
                "scale": 0.45 / math.sqrt(num_subjects),
                "anchor": [0.5, y]
            }
            
    elif mode == "grid":
        # 网格排列
        cols = math.ceil(math.sqrt(num_subjects))
        rows = math.ceil(num_subjects / cols)
        
        for i in range(num_subjects):
            suffix = chr(ord('a') + i)
            col = i % cols
            row = i // cols
            x = (col + 0.5) / cols
            y = (row + 0.5) / rows
            layouts[f"subject_{suffix}"] = {
                "scale": 0.4 / max(cols, rows),
                "anchor": [x, y]
            }
            
    return layouts


def auto_arrange(
    subjects: List[Dict[str, Any]],
    canvas_size: Tuple[int, int] = (1024, 1024),
    avoid_overlap: bool = True,
    margins: Tuple[float, float, float, float] = (0.1, 0.1, 0.1, 0.1)
) -> List[Dict[str, Any]]:
    """
    自动排列主体，避免重叠
    
    Args:
        subjects: 主体列表，每个包含 size 和 visual_area
        canvas_size: 画布尺寸
        avoid_overlap: 是否避免重叠
        margins: 边距 (top, right, bottom, left)
        
    Returns:
        包含 anchor 和 scale 的主体列表
    """
    n = len(subjects)
    if n == 0:
        return []
        
    # 基础布局
    base_layout = calculate_layout(n, canvas_size)
    
    results = []
    for i, subject in enumerate(subjects):
        suffix = chr(ord('a') + i)
        layout = base_layout.get(f"subject_{suffix}", {})
        
        # 根据视觉面积调整 scale
        visual_area = subject.get("visual_area", 0)
        if visual_area > 0:
            # 归一化
            avg_area = sum(s.get("visual_area", 1) for s in subjects) / n
            factor = math.sqrt(avg_area / visual_area)
            factor = max(0.75, min(1.25, factor))
            layout["scale"] = layout.get("scale", 0.3) * factor
            
        # 应用边距约束
        anchor = layout.get("anchor", [0.5, 0.5])
        anchor[0] = max(margins[3], min(1 - margins[1], anchor[0]))
        anchor[1] = max(margins[0], min(1 - margins[2], anchor[1]))
        layout["anchor"] = anchor
        
        results.append({
            **subject,
            **layout
        })
        
    # 避免重叠
    if avoid_overlap and n > 1:
        results = _resolve_overlaps(results, canvas_size)
        
    return results


def _resolve_overlaps(
    subjects: List[Dict[str, Any]],
    canvas_size: Tuple[int, int]
) -> List[Dict[str, Any]]:
    """解决主体重叠问题"""
    # 简单实现：检测重叠并分散
    for _ in range(10):  # 最多迭代 10 次
        has_overlap = False
        
        for i in range(len(subjects)):
            for j in range(i + 1, len(subjects)):
                overlap = _check_overlap(subjects[i], subjects[j], canvas_size)
                if overlap > 0.1:  # 超过 10% 重叠
                    has_overlap = True
                    # 分散
                    _push_apart(subjects[i], subjects[j])
                    
        if not has_overlap:
            break
            
    return subjects


def _check_overlap(
    a: Dict[str, Any],
    b: Dict[str, Any],
    canvas_size: Tuple[int, int]
) -> float:
    """检查两个主体的重叠比例"""
    # 计算边界框
    def get_bbox(subject):
        anchor = subject.get("anchor", [0.5, 0.5])
        scale = subject.get("scale", 0.3)
        size = canvas_size[0] * scale
        cx = canvas_size[0] * anchor[0]
        cy = canvas_size[1] * anchor[1]
        return (
            cx - size / 2,
            cy - size / 2,
            cx + size / 2,
            cy + size / 2
        )
        
    bbox_a = get_bbox(a)
    bbox_b = get_bbox(b)
    
    # 计算交集
    x_overlap = max(0, min(bbox_a[2], bbox_b[2]) - max(bbox_a[0], bbox_b[0]))
    y_overlap = max(0, min(bbox_a[3], bbox_b[3]) - max(bbox_a[1], bbox_b[1]))
    
    if x_overlap <= 0 or y_overlap <= 0:
        return 0
        
    overlap_area = x_overlap * y_overlap
    min_area = min(
        (bbox_a[2] - bbox_a[0]) * (bbox_a[3] - bbox_a[1]),
        (bbox_b[2] - bbox_b[0]) * (bbox_b[3] - bbox_b[1])
    )
    
    return overlap_area / min_area if min_area > 0 else 0


def _push_apart(a: Dict[str, Any], b: Dict[str, Any]):
    """将两个主体推开"""
    anchor_a = a.get("anchor", [0.5, 0.5])
    anchor_b = b.get("anchor", [0.5, 0.5])
    
    # 计算方向
    dx = anchor_b[0] - anchor_a[0]
    dy = anchor_b[1] - anchor_a[1]
    dist = math.sqrt(dx * dx + dy * dy)
    
    if dist < 0.01:
        dx, dy = 0.1, 0
        dist = 0.1
        
    # 归一化
    dx /= dist
    dy /= dist
    
    # 推开
    push = 0.05
    anchor_a[0] -= dx * push
    anchor_a[1] -= dy * push
    anchor_b[0] += dx * push
    anchor_b[1] += dy * push
    
    # 边界约束
    for anchor in [anchor_a, anchor_b]:
        anchor[0] = max(0.2, min(0.8, anchor[0]))
        anchor[1] = max(0.2, min(0.8, anchor[1]))
        
    a["anchor"] = anchor_a
    b["anchor"] = anchor_b
