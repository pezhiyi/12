#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图像增强模块

提供基础的图像增强功能
"""

from typing import Any, Tuple


def sharpen(image: Any, amount: float = 1.0) -> Any:
    """
    锐化图像
    
    Args:
        image: PIL Image 对象
        amount: 锐化强度 (0-2)
        
    Returns:
        锐化后的图像
    """
    try:
        from PIL import ImageFilter, ImageEnhance
        
        # 使用 UnsharpMask
        sharpened = image.filter(ImageFilter.UnsharpMask(
            radius=2,
            percent=int(100 * amount),
            threshold=3
        ))
        
        return sharpened
        
    except Exception:
        return image


def adjust_contrast(image: Any, factor: float = 1.2) -> Any:
    """
    调整对比度
    
    Args:
        image: PIL Image 对象
        factor: 对比度系数 (1.0 为原始，>1 增加，<1 降低)
        
    Returns:
        调整后的图像
    """
    try:
        from PIL import ImageEnhance
        
        enhancer = ImageEnhance.Contrast(image)
        return enhancer.enhance(factor)
        
    except Exception:
        return image


def adjust_brightness(image: Any, factor: float = 1.0) -> Any:
    """
    调整亮度
    
    Args:
        image: PIL Image 对象
        factor: 亮度系数
        
    Returns:
        调整后的图像
    """
    try:
        from PIL import ImageEnhance
        
        enhancer = ImageEnhance.Brightness(image)
        return enhancer.enhance(factor)
        
    except Exception:
        return image


def adjust_saturation(image: Any, factor: float = 1.0) -> Any:
    """
    调整饱和度
    
    Args:
        image: PIL Image 对象
        factor: 饱和度系数
        
    Returns:
        调整后的图像
    """
    try:
        from PIL import ImageEnhance
        
        enhancer = ImageEnhance.Color(image)
        return enhancer.enhance(factor)
        
    except Exception:
        return image


def add_border(
    image: Any,
    width: int = 2,
    color: Tuple[int, int, int, int] = (255, 255, 255, 255)
) -> Any:
    """
    添加边框
    
    Args:
        image: PIL Image 对象
        width: 边框宽度
        color: 边框颜色 (RGBA)
        
    Returns:
        添加边框后的图像
    """
    try:
        from PIL import Image, ImageDraw
        
        if image.mode != "RGBA":
            image = image.convert("RGBA")
            
        # 获取 alpha 通道
        alpha = image.split()[-1]
        
        # 创建边框
        from PIL import ImageFilter
        
        # 膨胀 alpha 通道
        dilated = alpha.filter(ImageFilter.MaxFilter(width * 2 + 1))
        
        # 创建边框层
        border_layer = Image.new("RGBA", image.size, color)
        border_layer.putalpha(dilated)
        
        # 合成
        result = Image.new("RGBA", image.size, (0, 0, 0, 0))
        result.paste(border_layer, (0, 0), border_layer)
        result.paste(image, (0, 0), image)
        
        return result
        
    except Exception:
        return image


def apply_shadow(
    image: Any,
    offset: Tuple[int, int] = (5, 5),
    blur: int = 10,
    color: Tuple[int, int, int, int] = (0, 0, 0, 128)
) -> Any:
    """
    添加阴影
    
    Args:
        image: PIL Image 对象
        offset: 阴影偏移 (x, y)
        blur: 模糊半径
        color: 阴影颜色 (RGBA)
        
    Returns:
        添加阴影后的图像
    """
    try:
        from PIL import Image, ImageFilter
        
        if image.mode != "RGBA":
            image = image.convert("RGBA")
            
        # 创建阴影
        shadow = Image.new("RGBA", (
            image.width + abs(offset[0]) + blur * 2,
            image.height + abs(offset[1]) + blur * 2
        ), (0, 0, 0, 0))
        
        # 将原图 alpha 用作阴影形状
        alpha = image.split()[-1]
        shadow_layer = Image.new("RGBA", image.size, color)
        shadow_layer.putalpha(alpha)
        
        # 放置阴影
        shadow_x = blur + max(0, offset[0])
        shadow_y = blur + max(0, offset[1])
        shadow.paste(shadow_layer, (shadow_x, shadow_y), shadow_layer)
        
        # 模糊
        shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
        
        # 放置原图
        orig_x = blur + max(0, -offset[0])
        orig_y = blur + max(0, -offset[1])
        shadow.paste(image, (orig_x, orig_y), image)
        
        return shadow
        
    except Exception:
        return image
