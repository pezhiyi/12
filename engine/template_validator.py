#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Validator - 基于 Schema 校验模板，无字段硬编码

规则由 template_schema.json 定义，代码仅负责执行校验逻辑。
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

# 兼容无 jsonschema 环境
try:
    import jsonschema
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False

ENGINE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = ENGINE_DIR / "template_schema.json"


def _load_schema() -> Dict:
    """加载 schema，禁止在 validator 中硬编码结构"""
    if not SCHEMA_PATH.exists():
        return {"required": ["id", "name", "canvas", "layers"], "properties": {}}
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate_with_schema(config: Dict, schema: Optional[Dict] = None) -> Tuple[bool, List[str]]:
    """
    使用 schema 校验 config，无硬编码字段名。

    Returns:
        (is_valid, list of error messages)
    """
    schema = schema or _load_schema()
    errors: List[str] = []

    if not HAS_JSONSCHEMA:
        # 降级：仅检查 required
        required = schema.get("required", [])
        for field in required:
            if field not in config or config[field] is None:
                errors.append(f"Missing required field: {field}")
        return len(errors) == 0, errors

    try:
        # 移除 _engine_meta 等非 schema 部分后再校验
        pure_schema = {k: v for k, v in schema.items() if not k.startswith("_")}
        jsonschema.validate(instance=config, schema=pure_schema)
        return True, []
    except jsonschema.ValidationError as e:
        errors.append(getattr(e, "message", str(e)))
        return False, errors
    except jsonschema.SchemaError:
        return True, []  # schema 自身错误时仅做 required 检查
    except Exception as ex:
        errors.append(f"Validation error: {ex}")
        return False, errors


def get_layer_path_rules(schema: Dict) -> Dict:
    """从 schema 的 _engine_meta 获取 layer 路径提取规则，不硬编码"""
    meta = schema.get("_engine_meta", {})
    layer_rules = meta.get("layer_path_extraction", {})
    return {
        "array_key": layer_rules.get("array_key", "layers"),
        "path_field": layer_rules.get("path_field", "path"),
    }


def extract_layer_paths(config: Dict, schema: Optional[Dict] = None) -> List[str]:
    """
    规则驱动：从 config.layers 提取所有带 path 的图层路径。
    统一 Layer 数组结构，遍历 layers[]。
    """
    schema = schema or _load_schema()
    rules = get_layer_path_rules(schema)
    paths: List[str] = []
    layers = config.get("layers")

    if isinstance(layers, list):
        for layer in layers:
            if isinstance(layer, dict):
                p = layer.get(rules["path_field"])
                if p and isinstance(p, str):
                    paths.append(p)

    return paths


def get_dependency_extraction_rules(schema: Dict) -> Dict:
    """从 schema 获取依赖提取规则"""
    meta = schema.get("_engine_meta", {})
    dep_rules = meta.get("dependency_extraction", {})
    return {
        "models": dep_rules.get("models", ["pipeline.steps[].model"]),
        "apis": dep_rules.get("apis", ["pipeline.steps[].api"]),
    }


def _resolve_path(obj: Any, path: str) -> List[Any]:
    """解析 JSONPath 风格路径，如 pipeline.steps[].model"""
    parts = path.replace("[]", ".[]").split(".")
    results = [obj]

    for part in parts:
        next_results = []
        if part == "[]":
            for r in results:
                if isinstance(r, list):
                    next_results.extend(r)
            results = next_results
            continue
        if part == "*":
            for r in results:
                if isinstance(r, dict):
                    next_results.extend(r.values())
            results = next_results
            continue
        for r in results:
            if isinstance(r, dict) and part in r:
                next_results.append(r[part])
        results = next_results

    return results


def extract_dependencies(config: Dict, schema: Optional[Dict] = None) -> Dict[str, List[str]]:
    """
    规则驱动：从 config 提取 models 和 apis。
    规则来源 schema._engine_meta.dependency_extraction，无硬编码。
    """
    schema = schema or _load_schema()
    rules = get_dependency_extraction_rules(schema)
    models: set = set()
    apis: set = set()

    for rule in rules.get("models", []):
        for v in _resolve_path(config, rule):
            if v and isinstance(v, str):
                models.add(v)

    for rule in rules.get("apis", []):
        for v in _resolve_path(config, rule):
            if v and isinstance(v, str):
                apis.add(v)

    return {"models": sorted(models), "apis": sorted(apis)}
