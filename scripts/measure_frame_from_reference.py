#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
从参考图 single_example.png 量算 frame 的 scale 和 anchor，用于 snacks_circle 模板配置。

原理：
1. 参考图是背景 + frame(零食) + 主体的合成结果
2. 通过分析参考图中 frame 元素的像素分布，反推 frame 的尺寸和中心位置
3. frame 图片 1943x2048，画布 1024x1024
4. scale = 实际显示尺寸 / 原图尺寸
5. anchor = 中心点在画布上的归一化位置 [0-1, 0-1]
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

def measure_frame_params():
    """分析参考图，计算 frame 的 scale 和 anchor"""
    from PIL import Image
    import numpy as np

    ref_path = PROJECT_ROOT / "templates/snack_circle/references/single_example.png"
    frame_path = PROJECT_ROOT / "templates/snack_circle/elements/frames/image-1758092104199-8058.png"
    bg_path = PROJECT_ROOT / "templates/snack_circle/backgrounds/image-1758092064678-7285.png"

    ref = Image.open(ref_path).convert("RGBA")
    frame = Image.open(frame_path).convert("RGBA")
    bg = Image.open(bg_path).convert("RGBA")

    w, h = ref.size  # 1024, 1024
    fw, fh = frame.size  # 1943, 2048

    # 方法：参考图 - 背景(缩放到1024) = 主体+frame 的差异
    # 背景需先 fit 到 1024x1024
    bg_resized = bg.resize((w, h), Image.Resampling.LANCZOS)
    ref_arr = np.array(ref)
    bg_arr = np.array(bg_resized)
    frame_alpha = np.array(frame.split()[3])

    # 获取 frame 原图的内容边界（非透明区域）
    rows, cols = np.where(frame_alpha > 128)
    if len(rows) == 0:
        return None
    f_top, f_bottom = rows.min(), rows.max()
    f_left, f_right = cols.min(), cols.max()
    f_content_h = f_bottom - f_top + 1
    f_content_w = f_right - f_left + 1
    f_center_x = (f_left + f_right) / 2
    f_center_y = (f_top + f_bottom) / 2

    # 在参考图中，零食元素主要在下方，颜色以红、黄为主
    # 通过颜色阈值找 snack 区域（排除黑色背景、白色/黄色圆环中心）
    r, g, b, a = ref_arr[:,:,0], ref_arr[:,:,1], ref_arr[:,:,2], ref_arr[:,:,3]
    # 红色系：R高 G低 B低（薯条袋、番茄酱）
    is_red = (r > 150) & (g < 180) & (b < 180)
    # 黄色系：薯条
    is_yellow = (r > 180) & (g > 150) & (b < 150)
    snack_mask = is_red | is_yellow
    # 排除中心偏上区域（狗的位置，灰白色）
    center_radius = 200
    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    dist_from_center = np.sqrt((xx - cx)**2 + (yy - cy)**2)
    center_region = dist_from_center < center_radius
    upper_half = yy < cy  # 上半部分
    snack_mask = snack_mask & (~center_region | ~upper_half)

    snack_rows, snack_cols = np.where(snack_mask)
    if len(snack_rows) < 100:
        # 备用：用参考图与背景的差异找非背景区域
        diff = np.abs(ref_arr.astype(float) - bg_arr.astype(float)).sum(axis=2)
        diff_mask = diff > 30
        snack_rows, snack_cols = np.where(diff_mask)
        # 只取下半部分
        snack_rows = snack_rows[snack_rows > h // 2 - 50]
        snack_cols = snack_cols[snack_rows > h // 2 - 50]
        if len(snack_rows) < 100:
            return None

    s_top, s_bottom = snack_rows.min(), snack_rows.max()
    s_left, s_right = snack_cols.min(), snack_cols.max()
    s_center_x = (s_left + s_right) / 2
    s_center_y = (s_top + s_bottom) / 2
    s_height = s_bottom - s_top + 1
    s_width = s_right - s_left + 1

    # scale: frame 在参考图中的显示高度 / frame 原图高度
    # frame 在参考图中的显示尺寸可由 snack 区域估算
    scale_by_h = s_height / fh
    scale_by_w = s_width / fw
    scale = min(scale_by_h, scale_by_w) * 1.0  # 略保守
    scale = max(0.35, min(0.5, scale))  # 限制在合理范围

    # anchor: snack 区域中心在画布上的归一化位置
    anchor_x = s_center_x / w
    anchor_y = s_center_y / h
    anchor_x = max(0.3, min(0.7, anchor_x))
    anchor_y = max(0.5, min(0.7, anchor_y))  # 零食在下半部分

    # 验证：用计算的 scale/anchor 检查是否溢出
    tw = int(fw * scale)
    th = int(fh * scale)
    if tw > w or th > h:
        fit = min(w / tw, h / th)
        tw, th = int(tw * fit), int(th * fit)
        scale = scale * fit
    px = int(w * anchor_x - tw / 2)
    py = int(h * anchor_y - th / 2)
    overflow_bottom = (py + th) - h
    overflow_top = -py

    # 若有溢出，调小 scale 或调 anchor
    if overflow_bottom > 0 or overflow_top > 0:
        if overflow_bottom > 0:
            max_th = h - py
            scale = min(scale, (max_th / 2) / fh * 2) if max_th > 0 else scale * 0.9
        if overflow_top > 0:
            max_top = py
            scale = min(scale, (max_top / 2) / fh * 2) if max_top > 0 else scale * 0.9

    # 仅限下半部分检测零食区域（狗在上方中心）
    snack_lower = snack_mask.copy()
    snack_lower[: int(h * 0.4)] = False  # 排除上半 40%
    rows_lo, cols_lo = np.where(snack_lower)
    if len(rows_lo) > 50:
        s_top2 = rows_lo.min()
        s_bottom2 = rows_lo.max()
        s_left2 = cols_lo.min()
        s_right2 = cols_lo.max()
        s_cy2 = (rows_lo.min() + rows_lo.max()) / 2
        s_cx2 = (cols_lo.min() + cols_lo.max()) / 2
        s_h2 = s_bottom2 - s_top2 + 1
        s_w2 = s_right2 - s_left2 + 1
        scale_h2 = s_h2 / fh
        scale_w2 = s_w2 / fw
        scale_lo = min(scale_h2, scale_w2) * 0.95
        scale_lo = max(0.35, min(0.5, scale_lo))
        anchor_y_lo = s_cy2 / h
        anchor_y_lo = max(0.52, min(0.65, anchor_y_lo))
        # 用下半部分结果（更符合参考图：零食在下方）
        scale = scale_lo
        anchor_y = anchor_y_lo
        anchor_x = s_cx2 / w
        anchor_x = max(0.45, min(0.55, anchor_x))

    return {
        "scale": round(float(scale), 3),
        "anchor": [round(float(anchor_x), 3), round(float(anchor_y), 3)],
        "measured_snack_bbox": (int(s_left), int(s_top), int(s_right), int(s_bottom)),
        "canvas_size": (w, h),
        "frame_original_size": (fw, fh),
    }

if __name__ == "__main__":
    result = measure_frame_params()
    if result:
        print(f"scale: {result['scale']}")
        print(f"anchor: {result['anchor']}")
        print(f"measured_snack_bbox: {result['measured_snack_bbox']}")
    else:
        print("Measurement failed")
        sys.exit(1)
