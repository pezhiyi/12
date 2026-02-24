#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Schema Loader - 加载模板 schema，无硬编码
"""

import json
from pathlib import Path
from typing import Dict, Any

ENGINE_DIR = Path(__file__).resolve().parent
DEFAULT_SCHEMA_PATH = ENGINE_DIR / "template_schema.json"


def load_schema(schema_path: Path = None) -> Dict[str, Any]:
    """加载 schema 文件"""
    path = schema_path or DEFAULT_SCHEMA_PATH
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
