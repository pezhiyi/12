#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Import - 导出模板转化为项目模板

入口脚本：仅调用 Orchestrator，不允许逻辑散落。
"""

import argparse
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 项目根：.cursor/skills/template-import/scripts/import.py -> parents[4]
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from engine.template_import_orchestrator import run_import


def main():
    parser = argparse.ArgumentParser(description="Import exported templates into project templates/")
    parser.add_argument("--source", type=Path, help="Single template source folder")
    parser.add_argument("--source-dir", type=Path, help="Batch: parent folder containing template subdirs")
    parser.add_argument("--id", dest="template_id", help="Template ID (for single import)")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if target exists")
    parser.add_argument("--no-validate", action="store_true", help="Skip template-loader validate after import")
    parser.add_argument("--dry-run", action="store_true", help="Check only, do not copy")
    args = parser.parse_args()

    result = run_import(
        source=args.source,
        source_dir=args.source_dir,
        template_id=args.template_id,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
        no_validate=args.no_validate,
        project_root=PROJECT_ROOT,
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))

    if result.get("status") == "error" or (
        result.get("status") == "failed" and not result.get("imported")
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
