#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Execution - 模板执行唯一入口

唯一运行入口，其他模块不得直接调用 compose。
流程：load from registry -> select variant -> validate -> normalize -> render -> export
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, List

# 项目路径
ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent


def _ensure_project_root():
    import sys
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))


def load_template_from_registry(template_id: str, project_root: Optional[Path] = None):
    """从 registry 加载模板配置，返回 (config, template_dir)"""
    _ensure_project_root()
    from engine.registry_manager import get_template_entry
    root = project_root or PROJECT_ROOT
    entry = get_template_entry(template_id)
    if not entry:
        raise FileNotFoundError(f"Template not in registry: {template_id}")
    template_dir = root / entry["path"]
    config_path = template_dir / "config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    return config, template_dir


def select_variant(config: Dict, variant_id: Optional[str] = None, template_dir: Optional[Path] = None) -> Dict:
    """合并 variant 到 base config"""
    if not variant_id:
        variants = config.get("variants") or {}
        variant_id = variants.get("default") or "single"
    tdir = template_dir or Path(config.get("_template_dir", "."))
    variant_path = Path(tdir) / "variants" / f"{variant_id}.json"
    if not variant_path.exists():
        return config
    variant = json.loads(variant_path.read_text(encoding="utf-8"))
    out = config.copy()
    if "layout" in variant:
        if "layout" not in out:
            out["layout"] = {}
        out["layout"].update(variant["layout"])
    if "layers" in variant and isinstance(variant["layers"], list):
        # Variant 可覆盖/补充 layers
        out["layers"] = variant["layers"]
    return out


def run_execution(
    template_id: str,
    variant_id: Optional[str] = None,
    subject_paths: Optional[List[Path]] = None,
    output_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    执行模板合成完整流程。

    1. load from registry
    2. select variant
    3. validate template
    4. normalize resources
    5. render layers
    6. export output
    """
    _ensure_project_root()
    from engine.template_migrator import migrate
    from engine.template_validator import validate_with_schema
    from engine.schema_loader import load_schema
    from engine.layer_renderer import render_layers

    root = project_root or PROJECT_ROOT

    # 1. Load from registry
    try:
        config, template_dir = load_template_from_registry(template_id, root)
    except Exception as e:
        return {"status": "error", "error": str(e)}

    # 确保 template_dir 为 Path
    if isinstance(template_dir, str):
        template_dir = root / template_dir
    config["_template_dir"] = str(template_dir)

    # 2. Migration
    config = migrate(config)

    # 3. Select variant
    config = select_variant(config, variant_id, template_dir)

    # 4. Validate
    schema = load_schema()
    valid, errors = validate_with_schema(config, schema)
    if not valid:
        return {"status": "validation_failed", "errors": errors}

    # 5. Render static layers（background, frame, decoration, effect）
    # Subject 由 layer-composition 处理，此处仅渲染非 subject 层
    static_types = ["background", "overlay", "frame", "decoration", "effect"]
    try:
        result_canvas = render_layers(config, template_dir, filter_types=static_types)
    except Exception as e:
        return {"status": "render_error", "error": str(e)}

    if result_canvas is None:
        return {"status": "error", "error": "Render failed"}

    # 6. Export
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result_canvas.save(output_path, "PNG")
        return {"status": "success", "output": str(output_path), "canvas": result_canvas}
    return {"status": "success", "canvas": result_canvas}
