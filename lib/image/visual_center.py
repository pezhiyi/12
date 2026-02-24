#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
视觉中心计算模块

计算图像的视觉中心和视觉面积
"""

from typing import Tuple, Any
import math


def find_visual_center(image: Any) -> Tuple[float, float]:
    """
    计算图像的视觉中心
    
    视觉中心是非透明像素的加权质心
    
    Args:
        image: PIL Image 对象（RGBA 模式）
        
    Returns:
        归一化的视觉中心坐标 (x, y)，范围 0-1
    """
    try:
        import numpy as np
        from PIL import Image
        
        if image.mode != "RGBA":
            image = image.convert("RGBA")
            
        # 获取 alpha 通道
        alpha = np.array(image.split()[-1])
        height, width = alpha.shape
        
        # 创建坐标网格
        y_coords, x_coords = np.mgrid[0:height, 0:width]
        
        # 计算加权质心
        total_weight = np.sum(alpha)
        if total_weight == 0:
            return (0.5, 0.5)
            
        center_x = np.sum(x_coords * alpha) / total_weight
        center_y = np.sum(y_coords * alpha) / total_weight
        
        # 归一化
        return (center_x / width, center_y / height)
        
    except ImportError:
        # 如果没有 numpy，返回默认中心
        return (0.5, 0.5)


def calculate_visual_area(image: Any) -> int:
    """
    计算图像的视觉面积
    
    视觉面积是非透明像素的数量
    
    Args:
        image: PIL Image 对象（RGBA 模式）
        
    Returns:
        非透明像素数量
    """
    try:
        import numpy as np
        
        if image.mode != "RGBA":
            image = image.convert("RGBA")
            
        alpha = np.array(image.split()[-1])
        
        # 计算非透明像素（alpha > 128）
        return int(np.sum(alpha > 128))
        
    except ImportError:
        # 如果没有 numpy，返回像素总数的估计
        return image.size[0] * image.size[1] // 2


def calculate_bounding_box(image: Any) -> Tuple[int, int, int, int]:
    """
    计算非透明区域的边界框
    
    Args:
        image: PIL Image 对象（RGBA 模式）
        
    Returns:
        边界框 (left, top, right, bottom)
    """
    try:
        import numpy as np
        
        if image.mode != "RGBA":
            image = image.convert("RGBA")
            
        alpha = np.array(image.split()[-1])
        
        # 找到非透明像素的位置
        rows = np.any(alpha > 0, axis=1)
        cols = np.any(alpha > 0, axis=0)
        
        if not np.any(rows) or not np.any(cols):
            return (0, 0, image.size[0], image.size[1])
            
        top, bottom = np.where(rows)[0][[0, -1]]
        left, right = np.where(cols)[0][[0, -1]]
        
        return (int(left), int(top), int(right), int(bottom))
        
    except ImportError:
        return (0, 0, image.size[0], image.size[1])


def crop_to_content(image: Any, padding: int = 10) -> Any:
    """
    裁剪图像到内容区域
    
    Args:
        image: PIL Image 对象
        padding: 边距像素
        
    Returns:
        裁剪后的图像
    """
    bbox = calculate_bounding_box(image)
    
    # 添加边距
    left = max(0, bbox[0] - padding)
    top = max(0, bbox[1] - padding)
    right = min(image.size[0], bbox[2] + padding)
    bottom = min(image.size[1], bbox[3] + padding)
    
    return image.crop((left, top, right, bottom))


def normalize_sizes(images: list, target_area: int = None) -> list:
    """
    归一化多个图像的视觉面积
    
    Args:
        images: PIL Image 列表
        target_area: 目标面积，如果不指定则使用平均值
        
    Returns:
        缩放系数列表
    """
    areas = [calculate_visual_area(img) for img in images]
    
    if target_area is None:
        target_area = sum(areas) / len(areas)
        
    factors = []
    for area in areas:
        if area > 0:
            factor = math.sqrt(target_area / area)
            factor = max(0.75, min(1.25, factor))
        else:
            factor = 1.0
        factors.append(factor)
        
    return factors
