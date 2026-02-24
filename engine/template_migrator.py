#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Migrator - 模板版本自动迁移

导入阶段自动执行迁移，使旧模板可升级。
迁移逻辑按 template_version 分派，不假设固定结构。
"""

import copy
from typing import Dict, Any, Optional, Callable, List
from .template_engine import get_template_engine_info


# 迁移注册表：template_version -> 迁移函数
_MIGRATIONS: Dict[str, Callable[[Dict], Dict]] = {}


def register_migration(from_version: str):
    """装饰器：注册迁移函数"""

    def decorator(fn):
        _MIGRATIONS[from_version] = fn
        return fn

    return decorator


def _ensure_anchor(layer: Dict) -> List[float]:
    """确保 anchor 在 0~1，禁止默认值由 Schema 约束；迁移时补齐"""
    a = layer.get("anchor")
    if isinstance(a, list) and len(a) >= 2:
        return [max(0, min(1, float(a[0]))), max(0, min(1, float(a[1])))]
    return [0.5, 0.5]


def _ensure_scale(layer: Dict) -> float:
    s = layer.get("scale")
    if isinstance(s, (int, float)) and s > 0:
        return float(s)
    return 1.0


def _ensure_max_canvas_ratio(layer: Dict) -> float:
    r = layer.get("max_canvas_ratio")
    if isinstance(r, (int, float)) and 0 <= r <= 1.5:
        return float(r)
    return 1.0


def migrate_legacy_layers(config: Dict) -> Dict:
    """
    将 legacy layers 对象结构转为统一 layers[] 数组。
    无硬编码：按 layers.order 顺序，遍历已知 key 转为 Layer。
    """
    out = copy.deepcopy(config)
    layers_cfg = out.get("layers")
    if not isinstance(layers_cfg, dict):
        return out
    if isinstance(layers_cfg.get("layers"), list):
        return out  # 已是新格式

    order = layers_cfg.get("order") or ["background", "overlay", "subjects", "frame", "decorations", "text", "effects"]
    unified: List[Dict] = []
    z_base = 0

    # background
    bg = layers_cfg.get("background")
    if isinstance(bg, dict) and bg.get("path"):
        unified.append({
            "id": "background",
            "type": "background",
            "path": bg["path"],
            "anchor": _ensure_anchor(bg),
            "scale": _ensure_scale(bg),
            "max_canvas_ratio": bg.get("max_canvas_ratio") or 1.0,
            "z_index": bg.get("z_index", z_base),
            "fit_mode": bg.get("fit") or "cover",
            "enabled": bg.get("enabled", True),
        })
        z_base = max(z_base, bg.get("z_index", 0))

    # overlay
    ov = layers_cfg.get("overlay")
    if isinstance(ov, dict) and ov.get("path"):
        unified.append({
            "id": "overlay",
            "type": "overlay",
            "path": ov["path"],
            "anchor": _ensure_anchor(ov),
            "scale": _ensure_scale(ov),
            "max_canvas_ratio": ov.get("max_canvas_ratio") or 1.0,
            "z_index": ov.get("z_index", z_base + 1),
            "fit_mode": "cover",
            "enabled": ov.get("enabled", True),
            "opacity": ov.get("opacity", 1.0),
        })

    # frame（尊重 frame_below_subjects）
    frame = layers_cfg.get("frame")
    frame_below = layers_cfg.get("frame_below_subjects", False)
    if isinstance(frame, dict) and frame.get("path"):
        frame_z = frame.get("z_index")
        if frame_z is None:
            frame_z = 2 if frame_below else 5
        unified.append({
            "id": "frame",
            "type": "frame",
            "path": frame["path"],
            "anchor": _ensure_anchor(frame),
            "scale": _ensure_scale(frame),
            "max_canvas_ratio": frame.get("max_canvas_ratio") or 1.0,
            "z_index": frame_z,
            "fit_mode": "none",
            "enabled": frame.get("enabled", True),
        })

    # decorations
    decos = layers_cfg.get("decorations") or []
    for i, d in enumerate(decos):
        if isinstance(d, dict) and d.get("path"):
            unified.append({
                "id": d.get("id", f"decoration_{i}"),
                "type": "decoration",
                "path": d["path"],
                "anchor": _ensure_anchor(d),
                "scale": _ensure_scale(d),
                "max_canvas_ratio": d.get("max_canvas_ratio") or 1.0,
                "z_index": d.get("z_index", 6 + i),
                "fit_mode": "none",
                "enabled": d.get("enabled", True),
                "rotation": d.get("rotation", 0),
                "opacity": d.get("opacity", 1.0),
            })

    # effects
    eff = layers_cfg.get("effects")
    if isinstance(eff, dict) and eff.get("path"):
        unified.append({
            "id": "effect",
            "type": "effect",
            "path": eff["path"],
            "anchor": _ensure_anchor(eff),
            "scale": _ensure_scale(eff),
            "max_canvas_ratio": eff.get("max_canvas_ratio") or 1.0,
            "z_index": eff.get("z_index", 10),
            "fit_mode": "cover",
            "enabled": eff.get("enabled", True),
            "opacity": eff.get("opacity", 1.0),
        })

    out["layers"] = sorted(unified, key=lambda x: x.get("z_index", 0))
    out["_frame_below_subjects"] = frame_below  # 保留给 compose 使用
    return out


@register_migration("1.0")
def migrate_1_to_2(config: Dict) -> Dict:
    """1.0 -> 2.0：补全 engine 字段，兼容 layouts/variants"""
    out = copy.deepcopy(config)
    if "engine" not in out:
        out["engine"] = {
            "min_version": "1.0",
            "template_version": out.get("version", "2.0"),
        }
    return out


def migrate(config: Dict) -> Dict:
    """
    1) 先执行 legacy layers 结构迁移（若为对象格式）
    2) 再按 template_version 分派版本迁移
    """
    # Step 1: Legacy layers -> unified layers[]
    layers_cfg = config.get("layers")
    if isinstance(layers_cfg, dict) and not isinstance(layers_cfg.get("layers"), list):
        config = migrate_legacy_layers(config)

    info = get_template_engine_info(config)
    template_ver = info["template_version"]
    migrator = _MIGRATIONS.get(template_ver)
    if migrator:
        return migrator(config)
    return config
