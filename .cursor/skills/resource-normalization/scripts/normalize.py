#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Resource Normalization - 归一化模板资源"""
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from engine.resource_normalizer import normalize_layer_resources
from engine.registry_manager import get_template_entry

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--template", required=True, help="template_id")
    p.add_argument("--write", action="store_true", help="Write normalized images back")
    args = p.parse_args()
    entry = get_template_entry(args.template)
    if not entry:
        print(json.dumps({"error": f"Template not found: {args.template}"}))
        return
    template_dir = PROJECT_ROOT / entry["path"]
    config_path = template_dir / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    result = normalize_layer_resources(config, template_dir, write_back=args.write)
    print(json.dumps({"resized": result["resized"], "count": len(result["resized"])}))

if __name__ == "__main__":
    main()
