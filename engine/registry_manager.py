#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Registry Manager - 模板注册表管理

Loader 只读 registry，不扫描目录。
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional

ENGINE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = ENGINE_DIR / "template_registry.json"


def _ensure_registry() -> Dict:
    """确保 registry 存在并返回内容"""
    if not REGISTRY_PATH.exists():
        REGISTRY_PATH.write_text(
            json.dumps({"version": "1.0", "templates": {}}, indent=2),
            encoding="utf-8",
        )
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def get_registry() -> Dict[str, Any]:
    """获取完整 registry"""
    return _ensure_registry()


def get_template_entry(template_id: str) -> Optional[Dict]:
    """获取单个模板注册项"""
    reg = get_registry()
    return reg.get("templates", {}).get(template_id)


def register_template(
    template_id: str,
    path: str,
    version: str,
    engine_version: str,
    status: str = "active",
    normalized: bool = False,
    **kwargs,
) -> None:
    """注册模板到 registry"""
    reg = get_registry()
    templates = reg.setdefault("templates", {})
    templates[template_id] = {
        "path": path,
        "version": version,
        "engine_version": engine_version,
        "status": status,
        "normalized": normalized,
        **kwargs,
    }
    REGISTRY_PATH.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")


def unregister_template(template_id: str) -> bool:
    """从 registry 移除模板"""
    reg = get_registry()
    templates = reg.get("templates", {})
    if template_id in templates:
        del templates[template_id]
        REGISTRY_PATH.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
        return True
    return False


def list_registered_templates() -> Dict[str, Dict]:
    """列出所有已注册模板"""
    reg = get_registry()
    return reg.get("templates", {})
