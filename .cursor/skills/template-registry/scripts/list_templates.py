#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""List registered templates"""
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from engine.registry_manager import list_registered_templates

def main():
    templates = list_registered_templates()
    print(json.dumps({"templates": templates}, indent=2))

if __name__ == "__main__":
    main()
