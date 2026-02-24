#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
背景移除 API 模块

使用前请阅读 README.md 了解各 API 的特点和选择建议。

可用 API:
- BiRefNet: 专业级背景移除（毛发、透明物体、复杂边缘）
- BackgroundRemover851: 标准背景移除（预算优先、批量处理）
"""

from lib.api.background_removal.birefnet import BiRefNet
from lib.api.background_removal.background_remover_851 import BackgroundRemover851

__all__ = [
    "BiRefNet",
    "BackgroundRemover851",
]


def choose_api(
    subject_type: str = "general",
    quality: str = "high",
    budget_priority: bool = False,
) -> str:
    """
    选择推荐的 API
    
    Args:
        subject_type: 主体类型 (pet/hair/transparent/simple/general)
        quality: 质量要求 (high/standard/preview)
        budget_priority: 是否预算优先
        
    Returns:
        API 类名
    """
    if subject_type in ["pet", "hair", "transparent"]:
        return "BiRefNet"
    
    if budget_priority or subject_type == "simple":
        return "BackgroundRemover851"
    
    return "BiRefNet"
