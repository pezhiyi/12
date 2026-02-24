#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""导入零食圈圈模板 - 避免命令行中文编码问题"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from engine.template_import_orchestrator import run_import

SOURCE = Path(r"d:\模板导出文件\零食圈圈")

if __name__ == "__main__":
    result = run_import(
        source=SOURCE,
        template_id="snack_circle",
        overwrite=True,
        no_validate=False,
        project_root=PROJECT_ROOT,
    )
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result.get("status") in ("success", "partial") and not result.get("failed") else 1)
