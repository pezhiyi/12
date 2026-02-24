#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""分析参考图，估算装饰元素位置，输出 config 片段"""
from PIL import Image
from pathlib import Path
import json

ref = Image.open("templates/snack_circle/references/single_example.png").convert("RGBA")
W, H = ref.size
print(f"Reference: {W}x{H}")

# 参考图描述：底部三食物 左(冰淇淋) 中(汉堡) 右(薯条)
# 画布 1024，食物高度约 head 的 1/4~1/3，head 约 0.5 画布 -> scale ~0.12
# anchor 为元素中心，归一化 0-1
config_decorations = [
    {"id": "deco_ice_cream", "path": "elements/frames/image-1758092136410-4009.png",
     "z_index": 6, "anchor": [0.35, 0.82], "scale": 0.12, "max_canvas_ratio": 1.0, "enabled": True},
    {"id": "deco_burger", "path": "elements/frames/image-1758092118099-6575.png",
     "z_index": 5, "anchor": [0.5, 0.8], "scale": 0.14, "max_canvas_ratio": 1.0, "enabled": True},
    {"id": "deco_fries", "path": "elements/frames/image-1758092104199-8058.png",
     "z_index": 6, "anchor": [0.65, 0.82], "scale": 0.12, "max_canvas_ratio": 1.0, "enabled": True},
]
print(json.dumps({"decorations": config_decorations}, indent=2, ensure_ascii=False))
