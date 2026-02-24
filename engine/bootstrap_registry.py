#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Bootstrap Registry - 将现有 templates/ 目录中的模板注册到 registry

用于从旧版本升级后，将未通过新导入流程的模板加入 registry。
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent  # engine/ -> auto_design_v1.1
sys.path.insert(0, str(PROJECT_ROOT))

from engine.registry_manager import register_template, get_registry
from engine.template_engine import get_engine_version


def bootstrap(project_root: Path = None) -> dict:
    """将 templates/ 下所有有效模板注册到 registry"""
    root = project_root or PROJECT_ROOT
    templates_dir = root / "templates"
    engine_dir = Path(__file__).resolve().parent
    registry_path = engine_dir / "template_registry.json"

    if not templates_dir.exists():
        return {"status": "skip", "reason": "templates dir not found", "registered": 0}

    registered = []
    for d in templates_dir.iterdir():
        if not d.is_dir() or d.name.startswith("_"):
            continue
        config_path = d / "config.json"
        if not config_path.exists():
            continue
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        tid = config.get("id", d.name)
        # 使用实际目录名作为 path，因为模板文件在 templates/{d.name}/
        register_template(
            template_id=tid,
            path=f"templates/{d.name}",
            version=config.get("version", "1.0"),
            engine_version=get_engine_version(),
            status="active",
        )
        registered.append(tid)

    return {"status": "success", "registered": registered, "count": len(registered)}


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    result = bootstrap()
    print(json.dumps(result, indent=2, ensure_ascii=False))
