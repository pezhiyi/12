#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Dependency Checker - 依赖扫描与校验

从 config 提取 models、apis（规则驱动，无硬编码）。
可选：对照可用服务列表校验，缺失时导入报错。
"""

from pathlib import Path
from typing import Dict, Any, List, Optional, Set

from .template_validator import extract_dependencies
from .schema_loader import load_schema

# 可选：项目内可用模型/API 清单路径，用于严格校验
# 若不存在则跳过严格校验，仅报告依赖
AVAILABLE_MODELS_PATH = Path(__file__).resolve().parents[1] / "config" / "available_models.json"
AVAILABLE_APIS_PATH = Path(__file__).resolve().parents[1] / "config" / "available_apis.json"


def _load_available_set(path: Path) -> Set[str]:
    """加载可用服务列表"""
    if not path.exists():
        return set()
    try:
        data = __import__("json").loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return set(data)
        if isinstance(data, dict):
            return set(data.get("models", data.get("apis", [])))
        return set()
    except Exception:
        return set()


def scan_dependencies(config: Dict, schema: Optional[Dict] = None) -> Dict[str, Any]:
    """
    规则驱动扫描 config 中的 models 与 apis。
    返回结构：{"models": [...], "apis": [...], "dependencies_ok": bool}
    """
    if schema is None:
        schema = load_schema()
    deps = extract_dependencies(config, schema)
    result = {
        "models": deps["models"],
        "apis": deps["apis"],
        "dependencies_ok": True,
    }

    # 严格模式：若有可用列表且存在，则校验
    if AVAILABLE_MODELS_PATH.exists():
        available = _load_available_set(AVAILABLE_MODELS_PATH)
        if available:
            missing = [m for m in deps["models"] if m not in available]
            if missing:
                result["dependencies_ok"] = False
                result["missing_models"] = missing

    if AVAILABLE_APIS_PATH.exists():
        available = _load_available_set(AVAILABLE_APIS_PATH)
        if available:
            missing = [a for a in deps["apis"] if a not in available]
            if missing:
                result["dependencies_ok"] = False
                result.setdefault("missing_apis", []).extend(missing)

    return result
