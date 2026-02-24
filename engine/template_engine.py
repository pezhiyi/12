#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Engine - 引擎版本与兼容性检查

- 当前引擎版本
- 模板 min_version 与引擎版本比较
- 不假设模板结构，从 config.engine 读取
"""

from typing import Dict, Any, Tuple
import re

# 引擎当前版本，唯一定义处
ENGINE_VERSION = "1.0"


def _parse_version(v: str) -> Tuple[int, ...]:
    """解析语义化版本为元组便于比较"""
    if not v or not isinstance(v, str):
        return (0, 0)
    parts = re.sub(r"[^0-9.]", "", v).split(".")[:3]
    return tuple(int(p) for p in parts if p.isdigit())


def get_engine_version() -> str:
    """获取当前引擎版本"""
    return ENGINE_VERSION


def get_template_engine_info(config: Dict) -> Dict[str, str]:
    """
    从 config 获取 engine 信息，无硬编码字段假设。
    若没有 engine 字段，返回默认兼容。
    """
    engine = config.get("engine") or {}
    return {
        "min_version": engine.get("min_version", "1.0"),
        "template_version": engine.get("template_version", config.get("version", "1.0")),
    }


def check_engine_compatibility(config: Dict) -> Tuple[bool, str]:
    """
    检查模板与引擎兼容性。

    Returns:
        (compatible, message)
    """
    info = get_template_engine_info(config)
    min_ver = info["min_version"]
    engine_ver = get_engine_version()

    min_tup = _parse_version(min_ver)
    engine_tup = _parse_version(engine_ver)

    if min_tup > engine_tup:
        return False, (
            f"Template requires engine min_version {min_ver}, "
            f"but current engine is {engine_ver}"
        )
    return True, "ok"
