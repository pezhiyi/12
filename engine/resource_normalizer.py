#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Resource Normalization - 资源尺寸归一化

防止任何 Layer 资源尺寸失控。
通用规则：max_allowed_size = canvas_max * max_canvas_ratio
禁止 if layer.type == "frame" 等特殊逻辑，统一 Layer 处理。
"""

from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def get_canvas_max(config: Dict) -> int:
    """从 config.canvas 获取画布最大边（短边用于比例计算）"""
    canvas = config.get("canvas") or {}
    w = canvas.get("width", 1024)
    h = canvas.get("height", 1024)
    return max(w, h)


def _get_layer_max_allowed(layer: Dict, canvas_max: int) -> int:
    """单个 layer 允许的最大边长"""
    ratio = layer.get("max_canvas_ratio")
    if ratio is None or not isinstance(ratio, (int, float)):
        ratio = 1.0
    ratio = max(0, min(1.5, float(ratio)))
    return int(canvas_max * ratio)


def _needs_resize(img_size: Tuple[int, int], max_allowed: int) -> bool:
    """资源是否超过允许尺寸"""
    return max(img_size) > max_allowed


def normalize_image(path: Path, max_allowed: int) -> Optional[Any]:
    """
    若图片尺寸超过 max_allowed，缩小至符合约束。
    保持宽高比。

    Returns:
        归一化后的 PIL Image，或 None
    """
    if not HAS_PIL or not path.exists():
        return None
    try:
        img = Image.open(path).convert("RGBA")
    except Exception:
        return None
    w, h = img.size
    if not _needs_resize((w, h), max_allowed):
        return img
    scale = max_allowed / max(w, h)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)


def normalize_layer_resources(
    config: Dict,
    template_dir: Path,
    layers: Optional[List[Dict]] = None,
    write_back: bool = False,
) -> Dict[str, Any]:
    """
    对指定 layers 执行资源归一化。
    规则驱动：从 config 获取 canvas、layers，无硬编码。

    Args:
        write_back: 若 True，将归一化后的图片写回原路径（覆盖）

    Returns:
        {"resized": [(path, orig_size, new_size)], "config": config}
    """
    canvas_max = get_canvas_max(config)
    layers = layers or config.get("layers") or []
    if not isinstance(layers, list):
        return {"resized": [], "config": config}

    resized = []
    for layer in layers:
        if not isinstance(layer, dict):
            continue
        path_str = layer.get("path")
        if not path_str:
            continue
        full_path = template_dir / path_str
        max_allowed = _get_layer_max_allowed(layer, canvas_max)
        if full_path.exists() and HAS_PIL:
            img = normalize_image(full_path, max_allowed)
            if img is not None:
                orig_img = Image.open(full_path)
                orig_size = orig_img.size
                orig_img.close()
                if img.size != orig_size:
                    resized.append((str(full_path), orig_size, img.size))
                    if write_back:
                        img.save(full_path, "PNG")
    return {"resized": resized, "config": config}
