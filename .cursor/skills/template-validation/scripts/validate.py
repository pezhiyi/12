#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Template Validation - 校验模板 config"""
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from engine.template_validator import validate_with_schema
from engine.schema_loader import load_schema

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True, help="config.json path")
    args = p.parse_args()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    schema = load_schema()
    valid, errors = validate_with_schema(config, schema)
    if valid:
        print(json.dumps({"valid": True}))
    else:
        print(json.dumps({"valid": False, "errors": errors}))

if __name__ == "__main__":
    main()
