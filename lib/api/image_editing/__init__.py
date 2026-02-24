#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图片编辑 API 模块

使用前请阅读 README.md 了解各 API 的特点和选择建议。

可用 API:
- Flux2Pro: 高质量编辑、风格转换
- NanoBananaPro: 中文文字、4K 分辨率
- NanoBanana: 中文文字、性价比最高
- FluxDev: 通用编辑、基础需求
"""

from lib.api.image_editing.flux_2_pro import Flux2Pro
from lib.api.image_editing.nano_banana import NanoBanana
from lib.api.image_editing.nano_banana_pro import NanoBananaPro
from lib.api.image_editing.flux_dev import FluxDev

__all__ = [
    "Flux2Pro",
    "NanoBanana",
    "NanoBananaPro",
    "FluxDev",
]


def choose_api(
    need_chinese_text: bool = False,
    need_4k: bool = False,
    need_high_quality: bool = False,
    budget_priority: bool = False,
) -> str:
    """
    选择推荐的 API
    
    Args:
        need_chinese_text: 是否需要渲染中文
        need_4k: 是否需要 4K 分辨率
        need_high_quality: 是否需要高质量编辑
        budget_priority: 是否优先考虑预算
        
    Returns:
        API 类名
    """
    if need_chinese_text:
        if need_4k:
            return "NanoBananaPro"
        else:
            return "NanoBanana"
    
    if need_high_quality and not budget_priority:
        return "Flux2Pro"
    
    return "FluxDev"
