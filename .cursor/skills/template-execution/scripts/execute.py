#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Template Execution - 唯一入口"""
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from engine.template_executor import run_execution

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--template", required=True)
    p.add_argument("--variant", default="single")
    p.add_argument("--output", help="Output path")
    args = p.parse_args()
    result = run_execution(
        template_id=args.template,
        variant_id=args.variant,
        output_path=Path(args.output) if args.output else None,
    )
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
