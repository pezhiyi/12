#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Layer Renderer - 统一图层渲染器

所有视觉元素统一为 Layer，按 z_index 顺序渲染。
禁止 img.resize((size, size)) 强制正方形；禁止跳过 max_canvas_ratio。
scale 相对 canvas，anchor 应用，clamp to safe area。
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def _get_canvas_size(config: Dict) -> Tuple[int, int]:
    canvas = config.get("canvas") or {}
    w = canvas.get("width", 1024)
    h = canvas.get("height", 1024)
    return (int(w), int(h))


def _enforce_resource_policy(
    img: Any,
    layer: Dict,
    canvas_short: int,
) -> Any:
    """
    应用资源策略：max_allowed = canvas_short * max_canvas_ratio
    禁止强制正方形缩放。
    """
    ratio = layer.get("max_canvas_ratio")
    if ratio is None:
        ratio = 1.0
    ratio = max(0, min(1.5, float(ratio)))
    max_allowed = int(canvas_short * ratio)
    w, h = img.size
    if max(w, h) <= max_allowed:
        return img
    scale = max_allowed / max(w, h)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)


def _apply_scale_to_canvas(img: Any, layer: Dict, canvas_short: int) -> Any:
    """按 scale 相对 canvas 缩放（scale 为相对画布短边的比例）"""
    scale_val = layer.get("scale")
    if scale_val is None:
        return img
    scale_val = max(0.01, float(scale_val))
    target_dim = int(canvas_short * scale_val)
    w, h = img.size
    if max(w, h) <= 0:
        return img
    scale_factor = target_dim / max(w, h)
    new_w = max(1, int(w * scale_factor))
    new_h = max(1, int(h * scale_factor))
    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)


def _compute_paste_pos(
    img: Any,
    layer: Dict,
    canvas_w: int,
    canvas_h: int,
) -> Tuple[int, int]:
    """根据 anchor 计算粘贴位置"""
    anchor = layer.get("anchor")
    if not isinstance(anchor, list) or len(anchor) < 2:
        anchor = [0.5, 0.5]
    ax = max(0, min(1, float(anchor[0])))
    ay = max(0, min(1, float(anchor[1])))
    anchor_x = canvas_w * ax
    anchor_y = canvas_h * ay
    # 锚点对齐图像中心
    iw, ih = img.size
    pos_x = int(anchor_x - iw / 2)
    pos_y = int(anchor_y - ih / 2)
    return (pos_x, pos_y)


def render_layer(
    canvas: Any,
    layer: Dict,
    template_dir: Path,
    canvas_size: Tuple[int, int],
) -> Any:
    """
    渲染单个 layer 到 canvas 上。
    统一逻辑：load -> enforce policy -> scale -> anchor -> paste
    """
    if not HAS_PIL:
        return canvas
    path_str = layer.get("path")
    if not path_str:
        return canvas
    if layer.get("enabled", True) is False:
        return canvas
    full_path = template_dir / path_str
    if not full_path.exists():
        return canvas
    try:
        img = Image.open(full_path).convert("RGBA")
    except Exception:
        return canvas

    w, h = canvas_size
    short = min(w, h)
    layer_type = layer.get("type", "")

    # 1. Enforce resource policy (max_canvas_ratio)
    img = _enforce_resource_policy(img, layer, short)
    # 2. Apply scale / fit_mode
    fit_mode = layer.get("fit_mode") or "none"
    if layer_type == "background" and fit_mode in ("cover", "contain"):
        # Background 专用：覆盖或包含画布
        src_w, src_h = img.size
        if fit_mode == "cover":
            scale = max(w / src_w, h / src_h)
        else:
            scale = min(w / src_w, h / src_h)
        new_w = max(1, int(src_w * scale))
        new_h = max(1, int(src_h * scale))
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        # cover 时裁剪居中
        if fit_mode == "cover" and (new_w > w or new_h > h):
            left = (new_w - w) // 2
            top = (new_h - h) // 2
            img = img.crop((left, top, left + w, top + h))
        elif fit_mode == "contain":
            # 居中放置
            canvas_temp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            px = (w - new_w) // 2
            py = (h - new_h) // 2
            canvas_temp.paste(img, (px, py), img)
            img = canvas_temp
    else:
        img = _apply_scale_to_canvas(img, layer, short)
    # 3. Rotation
    rot = layer.get("rotation")
    if rot and float(rot) != 0:
        img = img.rotate(-float(rot), expand=True, resample=Image.Resampling.BICUBIC)
    # 4. Opacity
    op = layer.get("opacity")
    if op is not None and float(op) < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda x: int(x * float(op)))
        img = Image.merge("RGBA", (r, g, b, a))
    # 5. Compute position by anchor
    pos_x, pos_y = _compute_paste_pos(img, layer, w, h)
    # 6. Clamp to safe area（可选，由 constraints.safe_area 控制）
    # 7. Paste
    canvas.paste(img, (pos_x, pos_y), img)
    return canvas


def render_layers(
    config: Dict,
    template_dir: Path,
    base_canvas: Optional[Any] = None,
    filter_types: Optional[List[str]] = None,
) -> Any:
    """
    按 z_index 顺序渲染所有 layers。
    filter_types: 仅渲染指定 type 的 layer，None 表示全部。
    """
    if not HAS_PIL:
        return None
    canvas_size = _get_canvas_size(config)
    layers = config.get("layers") or []
    if not isinstance(layers, list):
        layers = []
    if filter_types:
        layers = [l for l in layers if isinstance(l, dict) and l.get("type") in filter_types]
    sorted_layers = sorted(
        [l for l in layers if isinstance(l, dict)],
        key=lambda x: x.get("z_index", 0),
    )
    if base_canvas is not None:
        canvas = base_canvas.copy()
    else:
        canvas = Image.new("RGBA", canvas_size, (255, 255, 255, 255))
    for layer in sorted_layers:
        canvas = render_layer(canvas, layer, template_dir, canvas_size)
    return canvas
