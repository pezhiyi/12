#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Layer Rendering - 统一图层渲染"""
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from engine.layer_renderer import render_layers
from engine.registry_manager import get_template_entry
from engine.template_migrator import migrate

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--template", required=True)
    p.add_argument("--output", help="Output PNG path")
    p.add_argument("--types", nargs="*", help="Filter layer types")
    args = p.parse_args()
    entry = get_template_entry(args.template)
    if not entry:
        print(json.dumps({"error": f"Template not found: {args.template}"}))
        return
    template_dir = PROJECT_ROOT / entry["path"]
    config = json.loads((template_dir / "config.json").read_text(encoding="utf-8"))
    config = migrate(config)
    canvas = render_layers(config, template_dir, filter_types=args.types)
    if canvas and args.output:
        canvas.save(args.output, "PNG")
    print(json.dumps({"status": "ok", "output": args.output}))

if __name__ == "__main__":
    main()
