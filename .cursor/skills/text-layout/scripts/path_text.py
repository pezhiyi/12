#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
路径文字渲染器 - 按照 TEXT_LAYOUT_SPEC.md 规范实现

支持四种路径类型：
- circular: 圆形文字（完整圆环）
- arc: 弧形文字（部分圆弧）
- wave: 波浪文字（正弦曲线）
- straight/line: 直线文字

遵循 NAMING_SPEC v2.0:
- 使用 --output-dir 时自动生成递增文件名: layout_{NNN}.png
- 每次执行生成新文件，不覆盖已有文件

使用：
    python path_text.py --config config.json
    python path_text.py --config config.json --output-dir work/step_03_layout/
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Tuple, List, Dict, Any, Optional

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from PIL import Image, ImageDraw, ImageFont, ImageFilter

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.path_helper import PathHelper
from lib.utils.call_trace import check_and_warn


def hex_to_rgba(hex_color: str) -> Tuple[int, int, int, int]:
    """将 hex 颜色转换为 RGBA"""
    if not hex_color:
        return (255, 255, 255, 255)
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        return (r, g, b, 255)
    elif len(hex_color) == 8:
        r, g, b, a = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4, 6))
        return (r, g, b, a)
    else:
        return (255, 255, 255, 255)


class PathTextRenderer:
    """
    统一路径文字渲染器
    按照 TEXT_LAYOUT_SPEC.md 规范实现
    
    支持两种配置格式：
    1. 扁平格式：{"text": "xxx", "fontSize": 24, ...}
    2. 嵌套格式（模板格式）：{"text": {"default": "xxx"}, "style": {"font_size": 24}, ...}
    """
    
    def __init__(self):
        self.image: Optional[Image.Image] = None
        self.font: Optional[ImageFont.FreeTypeFont] = None
        self.canvas_width: int = 1024
        self.canvas_height: int = 1024
        self.font_size: int = 24
    
    def _normalize_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        将模板嵌套配置转换为扁平配置
        
        支持 fresh_blue_pink 模板的完整嵌套结构：
        - text: {default, repeat, separator, group_count, max_length, placeholder}
        - style: {font, font_size, color, font_weight, font_style, stroke_color, stroke_width, shadow}
        - path: {type, radius, radius_percent, start_angle, direction, group_count, group_spacing, char_spacing, auto_adjust}
        - position: {center_x, center_y}
        - transform: {left, top, scaleX, scaleY, angle, originX, originY}
        """
        normalized = dict(config)
        
        # === text 嵌套读取 ===
        text_config = config.get("text")
        if isinstance(text_config, dict):
            # 模板嵌套格式：{"text": {"default": "xxx", "repeat": true, ...}}
            normalized["text"] = text_config.get("default") or text_config.get("content", "")
            normalized["repeat"] = text_config.get("repeat", True)
            normalized["separator"] = text_config.get("separator", "")
            # group_count 可能在 text 或 path 中
            if "group_count" in text_config:
                normalized["groupCount"] = text_config.get("group_count")
            normalized["maxLength"] = text_config.get("max_length")
            normalized["placeholder"] = text_config.get("placeholder")
        # else: text 已经是字符串，保持原样
        
        # === style 嵌套读取 ===
        style = config.get("style", {})
        if style:
            # 字体
            if "font" in style and "fontFamily" not in normalized:
                normalized["fontFamily"] = style.get("font")
            # 字号
            if "font_size" in style and "fontSize" not in normalized:
                normalized["fontSize"] = style.get("font_size")
            # 颜色
            if "color" in style and "color" not in normalized:
                normalized["color"] = style.get("color")
            # 字重（新增）
            normalized["fontWeight"] = style.get("font_weight", "normal")
            # 字体样式（新增）
            normalized["fontStyle"] = style.get("font_style", "normal")
            # 描边
            if "stroke_color" in style and "strokeColor" not in normalized:
                normalized["strokeColor"] = style.get("stroke_color")
            if "stroke_width" in style and "strokeWidth" not in normalized:
                normalized["strokeWidth"] = style.get("stroke_width")
            # 阴影
            shadow = style.get("shadow")
            if shadow and isinstance(shadow, dict):
                normalized["shadowColor"] = shadow.get("color", "")
                normalized["shadowBlur"] = shadow.get("blur", 0)
                normalized["shadowOffsetX"] = shadow.get("offset_x") or (shadow.get("offset", [0, 0])[0] if shadow.get("offset") else 0)
                normalized["shadowOffsetY"] = shadow.get("offset_y") or (shadow.get("offset", [0, 0])[1] if shadow.get("offset") else 0)
        
        # === path 嵌套读取 ===
        path = config.get("path", {})
        if path:
            # 路径类型
            if "type" in path and "pathType" not in normalized:
                normalized["pathType"] = path.get("type")
            # 半径
            if "radius" in path and "radius" not in config:
                normalized["radius"] = path.get("radius")
            if "radius_percent" in path:
                normalized["radius_percent"] = path.get("radius_percent")
            if "radius_pixels" in path:
                normalized["radiusInPixels"] = path.get("radius_pixels")
            # 方向和角度
            if "direction" in path:
                normalized["direction"] = path.get("direction")
            if "start_angle" in path:
                normalized["startAngle"] = path.get("start_angle")
            # 组和间距
            if "group_count" in path:
                normalized["groupCount"] = path.get("group_count")
            if "group_spacing" in path:
                normalized["groupSpacing"] = path.get("group_spacing")
            if "char_spacing" in path:
                normalized["charSpacing"] = path.get("char_spacing")
            # auto_adjust（新增）
            normalized["autoAdjust"] = path.get("auto_adjust", False)
            # arc 参数
            if "arc_angle" in path:
                normalized["pathAngle"] = path.get("arc_angle")
            # wave 参数
            if "amplitude" in path:
                normalized["waveAmplitude"] = path.get("amplitude")
            if "frequency" in path:
                normalized["waveFrequency"] = path.get("frequency")
            if "width" in path:
                normalized["waveWidth"] = path.get("width")
        
        # === position 嵌套读取 ===
        position = config.get("position", {})
        if position:
            if "center_x" in position:
                normalized["centerX"] = position.get("center_x")
            if "center_y" in position:
                normalized["centerY"] = position.get("center_y")
            if "x" in position:
                normalized["left"] = position.get("x")
            if "y" in position:
                normalized["top"] = position.get("y")
        
        # === transform 嵌套读取（新增完整支持）===
        transform = config.get("transform", {})
        if transform:
            # 位置
            if "left" in transform:
                normalized["transformLeft"] = transform.get("left")
            if "top" in transform:
                normalized["transformTop"] = transform.get("top")
            # 偏移
            if "offset_x" in transform:
                normalized["offsetX"] = transform.get("offset_x")
            if "offset_y" in transform:
                normalized["offsetY"] = transform.get("offset_y")
            # 缩放（新增）
            normalized["scaleX"] = transform.get("scaleX", 1)
            normalized["scaleY"] = transform.get("scaleY", 1)
            # 旋转（新增）
            normalized["rotation"] = transform.get("angle", 0)
            # 原点（新增）
            normalized["originX"] = transform.get("originX", "center")
            normalized["originY"] = transform.get("originY", "center")
        
        return normalized
        
    def load_image(self, path: str) -> None:
        """加载背景图片"""
        self.image = Image.open(path).convert('RGBA')
        self.canvas_width, self.canvas_height = self.image.size
        print(f"Loaded image: {path}, size: {self.canvas_width}x{self.canvas_height}")
        
    def load_font(self, font_path: str = None, font_size: int = 24) -> None:
        """加载字体"""
        self.font_size = font_size
        if font_path and os.path.exists(font_path):
            self.font = ImageFont.truetype(font_path, font_size)
            print(f"Loaded font: {font_path}, size: {font_size}")
        else:
            self.font = ImageFont.load_default()
            print(f"Warning: Font not found ({font_path}), using default font")
            
    def render(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据配置渲染文字
        
        支持两种配置格式：
        1. 扁平格式：直接使用
        2. 嵌套格式（模板格式）：先通过 _normalize_config() 转换
        
        注意：自动缩放逻辑已移至 main() 函数，在加载字体之前执行。
        如果配置中有 designCanvasSize 参数，main() 会自动缩放 fontSize、centerX/Y 等参数。
        """
        # 先将嵌套配置转换为扁平配置
        normalized = self._normalize_config(config)
        
        # 获取路径类型（支持多种字段名）
        path_type = (
            normalized.get("pathType") or 
            normalized.get("textPath") or 
            normalized.get("type") or 
            "circular"
        )
        
        # 统一类型名称
        if path_type in ("circle", "circular", "circular_path"):
            path_type = "circular"
        elif path_type in ("straight", "line"):
            path_type = "line"
        
        print(f"Rendering {path_type} text...")
        
        # 渲染文字
        if path_type == "circular":
            result = self._render_circular(normalized)
        elif path_type == "arc":
            result = self._render_arc(normalized)
        elif path_type == "wave":
            result = self._render_wave(normalized)
        elif path_type == "line":
            result = self._render_line(normalized)
        else:
            raise ValueError(f"Unknown path type: {path_type}")
        
        # 应用后处理变换（scaleX/Y, rotation）
        result = self._apply_post_transform(normalized, result)
        
        return result
    
    def _apply_post_transform(self, config: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
        """
        应用后处理变换：scaleX, scaleY, rotation
        
        这些变换在文字渲染完成后对整个文字层进行。
        
        由于文字已经合成到背景图，这里采用以下策略：
        1. 对于小的变换（scaleX/Y 接近 1，rotation 接近 0），记录但不应用
        2. 对于明显的变换，应用到整体图像（会影响背景）
        
        注意：完整的 Fabric.js 兼容实现需要在合成前对文字层单独处理。
        当前实现主要用于记录变换参数，供后续需要时使用。
        """
        scale_x = config.get("scaleX", 1)
        scale_y = config.get("scaleY", 1)
        rotation = config.get("rotation", 0)
        origin_x = config.get("originX", "center")
        origin_y = config.get("originY", "center")
        
        # 如果没有变换，直接返回
        if abs(scale_x - 1) < 0.01 and abs(scale_y - 1) < 0.01 and abs(rotation) < 0.1:
            return result
        
        if self.image is None:
            return result
        
        print(f"Post-transform requested: scaleX={scale_x}, scaleY={scale_y}, rotation={rotation}°")
        
        # 获取变换中心点
        if origin_x == "center":
            center_x = self.canvas_width // 2
        elif origin_x == "left":
            center_x = 0
        else:  # right
            center_x = self.canvas_width
            
        if origin_y == "center":
            center_y = self.canvas_height // 2
        elif origin_y == "top":
            center_y = 0
        else:  # bottom
            center_y = self.canvas_height
        
        applied = False
        
        # 对于明显的旋转，应用变换
        # 注意：这会旋转整个图像（包括背景），仅在文字是主要内容时使用
        if abs(rotation) >= 1:
            # 旋转图像（绕中心点）
            # 注意：expand=False 保持原尺寸，可能会裁剪边缘
            self.image = self.image.rotate(
                -rotation,  # PIL 旋转方向与 Fabric.js 相反
                expand=False,
                center=(center_x, center_y),
                resample=Image.Resampling.BICUBIC,
                fillcolor=(0, 0, 0, 0)
            )
            applied = True
            print(f"Applied rotation: {rotation}° around ({center_x}, {center_y})")
        
        # 对于明显的缩放，记录但不应用（缩放整体图像通常不是期望的行为）
        if abs(scale_x - 1) >= 0.05 or abs(scale_y - 1) >= 0.05:
            print(f"Scale transform recorded but not applied: scaleX={scale_x}, scaleY={scale_y}")
            print("Note: To apply scale to text only, implement separate text layer rendering")
        
        result["postTransform"] = {
            "scaleX": scale_x,
            "scaleY": scale_y,
            "rotation": rotation,
            "originX": origin_x,
            "originY": origin_y,
            "applied": applied,
            "rotationApplied": abs(rotation) >= 1,
            "scaleApplied": False,  # 缩放未应用到整体图像
            "note": "Scale transforms require separate text layer implementation for precise control"
        }
        
        return result
    
    def _get_color(self, config: Dict) -> Tuple[int, int, int, int]:
        """获取文字颜色（支持多种字段名）"""
        color = (
            config.get("color") or 
            config.get("fill") or 
            config.get("textColor") or
            config.get("style", {}).get("color") or
            "#333333"
        )
        return hex_to_rgba(color)
    
    def _get_stroke(self, config: Dict) -> Tuple[str, int]:
        """获取描边参数"""
        stroke_color = (
            config.get("strokeColor") or 
            config.get("stroke") or
            config.get("style", {}).get("stroke_color") or
            ""
        )
        stroke_width = (
            config.get("strokeWidth") or
            config.get("style", {}).get("stroke_width") or
            0
        )
        return stroke_color, int(stroke_width)
    
    def _get_shadow(self, config: Dict) -> Dict:
        """获取阴影参数"""
        return {
            "color": config.get("shadowColor") or "",
            "blur": config.get("shadowBlur") or 0,
            "offsetX": config.get("shadowOffsetX") or 0,
            "offsetY": config.get("shadowOffsetY") or 0,
        }
    
    def _get_char_bbox(self, char: str) -> Tuple[int, int, int, int]:
        """获取字符边界框"""
        return self.font.getbbox(char)
    
    def _draw_char_with_effects(
        self,
        draw: ImageDraw.Draw,
        char: str,
        x: int,
        y: int,
        fill_color: Tuple[int, int, int, int],
        stroke_color: str = "",
        stroke_width: int = 0,
        shadow: Dict = None
    ) -> None:
        """绘制带效果的字符（描边、阴影）"""
        # 绘制阴影
        if shadow and shadow.get("color") and shadow.get("blur", 0) > 0:
            shadow_rgba = hex_to_rgba(shadow["color"])
            shadow_x = x + shadow.get("offsetX", 0)
            shadow_y = y + shadow.get("offsetY", 0)
            draw.text((shadow_x, shadow_y), char, font=self.font, fill=shadow_rgba)
        
        # 绘制描边
        if stroke_color and stroke_width > 0:
            stroke_rgba = hex_to_rgba(stroke_color)
            for dx in range(-stroke_width, stroke_width + 1):
                for dy in range(-stroke_width, stroke_width + 1):
                    if dx != 0 or dy != 0:
                        draw.text((x + dx, y + dy), char, font=self.font, fill=stroke_rgba)
        
        # 绘制文字
        draw.text((x, y), char, font=self.font, fill=fill_color)
    
    def _create_rotated_char_image(
        self,
        char: str,
        angle: float,
        fill_color: Tuple[int, int, int, int],
        stroke_color: str = "",
        stroke_width: int = 0,
        shadow: Dict = None
    ) -> Image.Image:
        """创建旋转后的字符图像"""
        # 创建足够大的透明画布
        char_size = self.font_size * 3
        char_img = Image.new('RGBA', (char_size, char_size), (0, 0, 0, 0))
        char_draw = ImageDraw.Draw(char_img)
        
        # 获取字符尺寸
        bbox = self._get_char_bbox(char)
        char_w = bbox[2] - bbox[0]
        char_h = bbox[3] - bbox[1]
        
        # 居中绘制
        char_x = char_size // 2 - char_w // 2
        char_y = char_size // 2 - char_h // 2 - bbox[1]
        
        # 绘制带效果的字符
        self._draw_char_with_effects(
            char_draw, char, char_x, char_y,
            fill_color, stroke_color, stroke_width, shadow
        )
        
        # 旋转：expand=True 避免裁切，保持字符完整比例（否则会像被纵向压扁）
        rotated = char_img.rotate(
            -angle,
            expand=True,
            center=(char_size // 2, char_size // 2),
            resample=Image.Resampling.BICUBIC
        )
        
        return rotated
    
    def _render_circular(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        圆形文字 - 完整圆环
        
        规范参数：
        - text: 文字内容
        - radius: 半径百分比（30-90）或像素值
        - radiusInPixels: 半径像素值（优先）
        - groupCount: 组数量（null=自动计算填满360度）
        - groupSpacing: 组间距（度）
        - charSpacing: 字符间距（度）
        - startAngle: 起始角度（度）
        - direction: 环绕方向 clockwise/counterclockwise
        - repeat: 是否重复文字
        - separator: 组间分隔符
        - centerX/centerY: 圆心位置
        - autoAdjust: 是否自动调整间距以完美填满360度
        """
        text = config.get("text", "")
        if not text:
            return {"status": "error", "message": "No text provided"}
        
        # 获取半径（支持百分比和像素）
        radius_pixels = config.get("radiusInPixels") or config.get("radius_pixels")
        if radius_pixels:
            radius = int(radius_pixels)
        else:
            radius_percent = config.get("radius") or config.get("radius_percent") or 80
            # 如果是小数（0-1），转换为百分比
            if isinstance(radius_percent, float) and radius_percent <= 1:
                radius_percent = radius_percent * 100
            # 百分比转像素（相对画布短边）
            canvas_short = min(self.canvas_width, self.canvas_height)
            radius = int(canvas_short * radius_percent / 200)
        
        # 获取其他参数
        direction = config.get("direction", "clockwise")
        group_count = config.get("groupCount") or config.get("group_count")
        group_spacing = config.get("groupSpacing") or config.get("group_spacing") or 20
        char_spacing = config.get("charSpacing") or config.get("char_spacing") or 5
        start_angle = config.get("startAngle") or config.get("start_angle") or 0
        repeat = config.get("repeat", True)
        separator = config.get("separator", "")
        auto_adjust = config.get("autoAdjust") or config.get("auto_adjust") or False
        
        # 圆心位置
        center_x = config.get("centerX") or config.get("center_x") or self.canvas_width // 2
        center_y = config.get("centerY") or config.get("center_y") or self.canvas_height // 2
        
        # 位置配置（嵌套格式）
        position = config.get("position", {})
        if position:
            center_x = position.get("center_x", center_x)
            center_y = position.get("center_y", center_y)
        
        # 样式参数
        fill_color = self._get_color(config)
        stroke_color, stroke_width = self._get_stroke(config)
        shadow = self._get_shadow(config)
        
        # 处理分隔符
        if separator and repeat:
            text = text + separator
        
        # 计算字符角度（不含间距的基础角度）
        def get_char_base_angle(char: str) -> float:
            bbox = self._get_char_bbox(char)
            char_width = bbox[2] - bbox[0]
            angle = (char_width / radius) * (180 / math.pi)
            return angle
        
        # 计算字符角度（含间距）
        def get_char_angle(char: str, spacing: float) -> float:
            return get_char_base_angle(char) + spacing
        
        # 计算一组文字的基础角度（不含间距）
        char_count_in_group = len(text)
        base_group_angle = sum(get_char_base_angle(c) for c in text)
        
        # 计算一组文字的总角度（含字符间距）
        group_angle = base_group_angle + char_spacing * char_count_in_group
        
        # 自动计算 group_count
        if group_count is None and repeat:
            total_group_angle = group_angle + group_spacing
            group_count = max(1, int(round(360.0 / total_group_angle)))
        elif group_count is None:
            group_count = 1
        
        # === auto_adjust 逻辑（智能调整 groupCount + 字号）===
        # 核心目标：保持字号接近模板设计值，通过减少 groupCount 来适应长文字
        # 策略：
        #   1. 先计算当前 groupCount 需要多大程度缩小字号
        #   2. 如果字号需要缩小超过阈值（如 85%），则减少 groupCount
        #   3. 迭代直到找到合适的 groupCount，使字号保持在可接受范围（>=85%）
        
        adjusted_group_spacing = group_spacing
        adjusted_char_spacing = char_spacing
        original_group_count = group_count
        
        use_uniform_angle = False
        uniform_char_angle = 0.0
        
        # 智能调整的字号保持阈值：字号不应缩小到设计值的 85% 以下
        FONT_SIZE_KEEP_RATIO = 0.85
        # groupCount 最小值
        MIN_GROUP_COUNT = 2
        
        if auto_adjust and group_count > 0:
            total_available_angle = 360.0
            orig_font_size = self.font_size
            font_path = config.get("fontFamily") or config.get("font_family")
            if font_path and not os.path.isabs(font_path):
                font_path = str(PROJECT_ROOT / font_path)
            
            # === 智能 groupCount 调整 ===
            # 计算在当前 groupCount 下，保持字号 >= 85% 是否可行
            # 如果不可行，减少 groupCount 直到可行
            
            best_group_count = group_count
            best_font_scale = 0.0
            best_group_spacing = group_spacing
            
            # 策略：优先选择较大的 groupCount（文字分布更均匀），允许字号缩小到 85%
            # 从大到小遍历 groupCount，找第一个字号缩放 >= 85% 的
            # 
            # 核心目标：
            #   1. 字号保持在设计值的 85% 以上
            #   2. groupCount 尽量大（文字分布均匀）
            #   3. 如果原始 groupCount 下字号需要缩太多，则减少 groupCount
            
            for try_group_count in range(group_count, MIN_GROUP_COUNT - 1, -1):
                required_total_group_angle = total_available_angle / try_group_count
                test_group_spacing = required_total_group_angle - group_angle
                
                if test_group_spacing >= 5.0:
                    # 当前字号可以放下，无需缩小 - 完美！
                    best_group_count = try_group_count
                    best_font_scale = 1.0
                    best_group_spacing = test_group_spacing
                    break
                else:
                    # 需要缩小字号，计算需要缩小多少
                    min_group_spacing = 5.0
                    angle_for_chars = required_total_group_angle - min_group_spacing
                    
                    if char_count_in_group > 0 and angle_for_chars > 0 and group_angle > 0:
                        # 字号缩小时，group_angle 也成比例缩小
                        # 需要：group_angle * scale <= angle_for_chars
                        # 所以：scale <= angle_for_chars / group_angle
                        needed_scale = (angle_for_chars / group_angle) * 0.98  # 留一点余量
                        
                        if needed_scale >= FONT_SIZE_KEEP_RATIO:
                            # 这个 groupCount 下，字号缩小在可接受范围（>=85%）
                            best_group_count = try_group_count
                            best_font_scale = min(0.98, needed_scale)  # 不超过 98%
                            best_group_spacing = min_group_spacing
                            break
                        # 否则继续尝试更小的 groupCount
            else:
                # 所有 groupCount 都不满足 85% 阈值，选择最小 groupCount
                # 此时会用最小 groupCount，允许较大的字号缩小
                best_group_count = MIN_GROUP_COUNT
                required_total_group_angle = total_available_angle / MIN_GROUP_COUNT
                min_group_spacing = 5.0
                angle_for_chars = required_total_group_angle - min_group_spacing
                if char_count_in_group > 0 and angle_for_chars > 0 and base_group_angle > 0:
                    needed_scale = (angle_for_chars / base_group_angle) * 0.95
                    best_font_scale = max(0.50, needed_scale)
                    best_group_spacing = min_group_spacing
                else:
                    best_font_scale = 0.50
                    best_group_spacing = 0
            
            # 应用最佳 groupCount
            if best_group_count != original_group_count:
                print(f"Smart adjust: groupCount {original_group_count} -> {best_group_count} (text has {char_count_in_group} chars)")
            group_count = best_group_count
            
            # 如果找到了需要缩小字号的方案（best_font_scale < 1.0），直接应用
            if best_font_scale > 0 and best_font_scale < 1.0 and font_path and os.path.exists(font_path):
                new_font_size = max(24, int(orig_font_size * best_font_scale))
                self.load_font(font_path, new_font_size)
                # 重新计算缩小字号后的 group_angle
                base_group_angle = sum(get_char_base_angle(c) for c in text)
                group_angle = base_group_angle + char_spacing * char_count_in_group
                # 重新计算 group_spacing 使得 total = 360°
                required_total_group_angle = total_available_angle / group_count
                adjusted_group_spacing = required_total_group_angle - group_angle
                adjusted_char_spacing = char_spacing
                final_scale = new_font_size / orig_font_size
                print(f"Auto-adjust: font size {orig_font_size} -> {new_font_size} (scale={final_scale:.2f}, groupCount={group_count})")
            elif best_font_scale == 1.0:
                # 不需要缩小字号，使用计算好的 group_spacing
                adjusted_group_spacing = best_group_spacing
                adjusted_char_spacing = char_spacing
            else:
                # 重新计算该 groupCount 下的参数（兜底逻辑）
                required_total_group_angle = total_available_angle / group_count
                adjusted_group_spacing = required_total_group_angle - group_angle
                
                # 如果仍需要缩小字号
                if adjusted_group_spacing < 5.0 and font_path and os.path.exists(font_path):
                    min_group_spacing = 5.0
                    angle_for_chars = required_total_group_angle - min_group_spacing
                    
                    if char_count_in_group > 0 and angle_for_chars > 0 and base_group_angle > 0:
                        scale = (angle_for_chars / base_group_angle) * 0.95
                        scale = max(0.50, min(0.98, scale))
                        
                        scale_min = 0.50
                        fit_ok = False
                        while scale >= scale_min:
                            new_font_size = max(24, int(orig_font_size * scale))
                            self.load_font(font_path, new_font_size)
                            base_group_angle = sum(get_char_base_angle(c) for c in text)
                            group_angle = base_group_angle + char_spacing * char_count_in_group
                            adjusted_group_spacing = required_total_group_angle - group_angle
                            if adjusted_group_spacing >= 0:
                                adjusted_char_spacing = char_spacing
                                final_scale = new_font_size / orig_font_size
                                print(f"Auto-adjust: font size {orig_font_size} -> {new_font_size} (scale={final_scale:.2f}, groupCount={group_count})")
                                fit_ok = True
                                break
                            scale *= 0.90
                            if scale < scale_min:
                                break
                        
                        if not fit_ok:
                            self.load_font(font_path, max(24, int(orig_font_size * scale_min)))
                            use_uniform_angle = True
                            total_chars = group_count * char_count_in_group
                            uniform_char_angle = 360.0 / total_chars
                            group_angle = uniform_char_angle * char_count_in_group
                            adjusted_group_spacing = 0.0
                            adjusted_char_spacing = 0
                            print(f"Auto-adjust: keep font at 50% (size={max(24, int(orig_font_size * scale_min))}), uniform spacing {uniform_char_angle:.2f}°/char")
            
            # 确保 group_spacing 不为负
            if adjusted_group_spacing < 0:
                use_uniform_angle = True
                total_chars = group_count * char_count_in_group
                uniform_char_angle = 360.0 / total_chars if total_chars > 0 else 10.0
                group_angle = uniform_char_angle * char_count_in_group
                adjusted_group_spacing = 0.0
                adjusted_char_spacing = 0
            
            print(f"Auto-adjust enabled: group_spacing {group_spacing if not use_uniform_angle else 'N/A'}° -> {adjusted_group_spacing:.2f}°, "
                  f"char_spacing {char_spacing}° -> {adjusted_char_spacing:.2f}°"
                  + (f", uniform_char_angle={uniform_char_angle:.2f}°" if use_uniform_angle else "")
                  + (f" [groupCount: {original_group_count} -> {group_count}]" if group_count != original_group_count else ""))
        
        # 使用调整后的值
        char_spacing = adjusted_char_spacing
        group_spacing = adjusted_group_spacing
        total_group_angle = group_angle + group_spacing
        
        # 方向系数
        dir_mult = 1 if direction == "clockwise" else -1
        
        print(f"Circular text: \"{text}\"")
        print(f"Radius: {radius}px, Center: ({center_x}, {center_y})")
        print(f"Group angle: {group_angle:.1f}°, Group count: {group_count}, Total: {group_count * total_group_angle:.1f}°")
        print(f"Direction: {direction}, Start angle: {start_angle}°, Auto-adjust: {auto_adjust}")
        
        # 创建文字层
        text_layer = Image.new('RGBA', (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        
        # 生成所有字符
        char_count = 0
        for group_idx in range(group_count):
            group_start_angle = start_angle + group_idx * total_group_angle * dir_mult
            current_angle = group_start_angle
            
            for char in text:
                if use_uniform_angle:
                    char_angle = uniform_char_angle
                else:
                    char_angle = get_char_angle(char, char_spacing)
                char_center_angle = current_angle + (char_angle / 2) * dir_mult
                
                # 转换为弧度（-90 因为从顶部12点开始）
                angle_rad = (char_center_angle - 90) * (math.pi / 180)
                
                # 计算位置
                x = center_x + radius * math.cos(angle_rad)
                y = center_y + radius * math.sin(angle_rad)
                
                # 创建旋转字符（expand=True 时尺寸可能变大，按实际尺寸居中粘贴）
                rotated = self._create_rotated_char_image(
                    char, char_center_angle,
                    fill_color, stroke_color, stroke_width, shadow
                )
                paste_x = int(x - rotated.width // 2)
                paste_y = int(y - rotated.height // 2)
                text_layer.paste(rotated, (paste_x, paste_y), rotated)
                
                current_angle += char_angle * dir_mult
                char_count += 1
        
        # 合成
        self.image = Image.alpha_composite(self.image, text_layer)
        print(f"Generated {char_count} characters")
        
        return {
            "status": "success",
            "pathType": "circular",
            "charCount": char_count,
            "groupCount": group_count,
            "totalAngleUsed": group_count * total_group_angle,
            "autoAdjusted": auto_adjust,
            "adjustedCharSpacing": char_spacing if auto_adjust else None,
            "adjustedGroupSpacing": group_spacing if auto_adjust else None
        }
    
    def _render_arc(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        弧形文字 - 部分圆弧
        
        规范参数：
        - text: 文字内容
        - pathRadius: 弧形半径（像素）
        - pathAngle: 弧形角度（度，正值上弧，负值下弧）
        - pathCharSpacing: 字符间距
        - centerX/centerY: 圆心位置
        - offsetX/offsetY: 位置偏移
        """
        text = config.get("text", "")
        if not text:
            return {"status": "error", "message": "No text provided"}
        
        # 获取参数（支持多种命名）
        radius = (
            config.get("pathRadius") or 
            config.get("radius") or
            config.get("path", {}).get("radius") or
            100
        )
        
        # pathAngle: 正值上弧，负值下弧，绝对值越大越弯
        path_angle = (
            config.get("pathAngle") or 
            config.get("arcAngle") or
            config.get("arc_angle") or
            config.get("path", {}).get("arc_angle") or
            0
        )
        
        char_spacing = (
            config.get("pathCharSpacing") or
            config.get("charSpacing") or
            config.get("char_spacing") or
            config.get("path", {}).get("char_spacing") or
            0
        )
        
        # 位置参数
        center_x = config.get("centerX") or config.get("center_x") or self.canvas_width // 2
        center_y = config.get("centerY") or config.get("center_y") or self.canvas_height // 2
        offset_x = config.get("offsetX") or config.get("offset_x") or 0
        offset_y = config.get("offsetY") or config.get("offset_y") or 0
        
        # 位置配置（嵌套格式）
        position = config.get("position", {})
        if position:
            center_x = position.get("center_x", center_x)
            center_y = position.get("center_y", center_y)
            offset_x = position.get("offset_x", offset_x)
            offset_y = position.get("offset_y", offset_y)
        
        transform = config.get("transform", {})
        if transform:
            offset_x = transform.get("offset_x", offset_x)
            offset_y = transform.get("offset_y", offset_y)
        
        # 应用偏移
        center_x += offset_x
        center_y += offset_y
        
        # 样式参数
        fill_color = self._get_color(config)
        stroke_color, stroke_width = self._get_stroke(config)
        shadow = self._get_shadow(config)
        
        char_count = len(text)
        if char_count == 0:
            return {"status": "error", "message": "Empty text"}
        
        # pathAngle 决定弧形方向和弯曲度
        # 正值：上弧（文字在圆的下方，朝上看）
        # 负值：下弧（文字在圆的上方，朝下看）
        is_upper_arc = path_angle >= 0
        arc_angle_abs = abs(path_angle) if path_angle != 0 else 120
        
        # 计算总弧度
        total_arc_rad = arc_angle_abs * (math.pi / 180)
        
        # 每个字符间隔的角度
        if char_count > 1:
            # 考虑字符间距
            total_spacing = char_spacing * (char_count - 1)
            angle_per_char = (total_arc_rad - total_spacing * (math.pi / 180)) / (char_count - 1)
        else:
            angle_per_char = 0
        
        # 根据方向调整圆心和起始角度
        if is_upper_arc:
            # 上弧：圆心在文字下方
            actual_center_y = center_y + radius
            start_angle_rad = -math.pi / 2 - total_arc_rad / 2
        else:
            # 下弧：圆心在文字上方
            actual_center_y = center_y - radius
            start_angle_rad = math.pi / 2 - total_arc_rad / 2
        
        print(f"Arc text: \"{text}\"")
        print(f"Radius: {radius}px, PathAngle: {path_angle}° ({'upper' if is_upper_arc else 'lower'} arc)")
        
        # 创建文字层
        text_layer = Image.new('RGBA', (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        
        # 绘制每个字符
        for i, char in enumerate(text):
            # 计算当前字符的角度
            char_angle_rad = start_angle_rad + i * (angle_per_char + char_spacing * math.pi / 180)
            
            # 计算位置
            x = center_x + radius * math.cos(char_angle_rad)
            y = actual_center_y + radius * math.sin(char_angle_rad)
            
            # 计算旋转角度（字符朝向）
            if is_upper_arc:
                rotation_angle = math.degrees(char_angle_rad) + 90
            else:
                rotation_angle = math.degrees(char_angle_rad) - 90
            
            # 创建旋转字符（按旋转后实际尺寸居中粘贴）
            rotated = self._create_rotated_char_image(
                char, rotation_angle,
                fill_color, stroke_color, stroke_width, shadow
            )
            paste_x = int(x - rotated.width // 2)
            paste_y = int(y - rotated.height // 2)
            text_layer.paste(rotated, (paste_x, paste_y), rotated)
        
        # 合成
        self.image = Image.alpha_composite(self.image, text_layer)
        print(f"Generated {char_count} characters on arc")
        
        return {
            "status": "success",
            "pathType": "arc",
            "charCount": char_count,
            "pathAngle": path_angle
        }
    
    def _render_wave(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        波浪文字 - 正弦曲线路径
        
        规范参数：
        - text: 文字内容
        - waveAmplitude: 波浪振幅（像素）
        - waveFrequency: 波浪频率（波数）
        - pathCharSpacing: 字符间距
        - centerX/centerY: 中心位置
        - offsetX/offsetY: 位置偏移
        """
        text = config.get("text", "")
        if not text:
            return {"status": "error", "message": "No text provided"}
        
        # 获取参数（支持多种命名）
        amplitude = (
            config.get("waveAmplitude") or 
            config.get("amplitude") or
            config.get("path", {}).get("amplitude") or
            10
        )
        
        frequency = (
            config.get("waveFrequency") or 
            config.get("frequency") or
            config.get("path", {}).get("frequency") or
            2
        )
        
        wave_width = (
            config.get("waveWidth") or
            config.get("wave_width") or
            config.get("path", {}).get("wave_width") or
            config.get("path", {}).get("width") or
            None  # 如果没有指定，根据文字自动计算
        )
        
        char_spacing = (
            config.get("pathCharSpacing") or
            config.get("charSpacing") or
            config.get("letterSpacing") or
            config.get("letter_spacing") or
            0
        )
        
        # 位置参数
        center_x = config.get("centerX") or config.get("center_x") or self.canvas_width // 2
        center_y = config.get("centerY") or config.get("center_y") or self.canvas_height // 2
        offset_x = config.get("offsetX") or config.get("offset_x") or 0
        offset_y = config.get("offsetY") or config.get("offset_y") or 0
        
        # 位置配置（嵌套格式）
        position = config.get("position", {})
        if position:
            center_x = position.get("center_x", center_x)
            center_y = position.get("center_y", center_y)
            offset_x = position.get("offset_x", offset_x)
            offset_y = position.get("offset_y", offset_y)
        
        transform = config.get("transform", {})
        if transform:
            offset_x = transform.get("offset_x", offset_x)
            offset_y = transform.get("offset_y", offset_y)
        
        # 应用偏移
        center_y += offset_y
        
        # 样式参数
        fill_color = self._get_color(config)
        stroke_color, stroke_width = self._get_stroke(config)
        shadow = self._get_shadow(config)
        
        char_count = len(text)
        if char_count == 0:
            return {"status": "error", "message": "Empty text"}
        
        # 计算文字总宽度
        total_width = 0
        char_widths = []
        for char in text:
            bbox = self._get_char_bbox(char)
            w = bbox[2] - bbox[0] + char_spacing
            char_widths.append(w)
            total_width += w
        
        # 如果没有指定 wave_width，使用文字宽度
        if wave_width is None:
            wave_width = total_width
        
        # 计算起始 X 位置（居中）
        start_x = center_x - total_width / 2
        
        print(f"Wave text: \"{text}\"")
        print(f"Amplitude: {amplitude}px, Frequency: {frequency}")
        
        # 创建文字层
        text_layer = Image.new('RGBA', (self.canvas_width, self.canvas_height), (0, 0, 0, 0))
        
        # 绘制每个字符
        current_x = start_x
        for i, char in enumerate(text):
            # 计算 Y 位置（正弦波）
            # 使用当前位置相对于起始位置的比例
            progress = (current_x - start_x + char_widths[i] / 2) / total_width
            phase = progress * frequency * 2 * math.pi
            y = center_y + amplitude * math.sin(phase)
            
            # 计算切线方向（用于字符旋转）
            tangent_slope = amplitude * frequency * 2 * math.pi / total_width * math.cos(phase)
            rotation_angle = math.degrees(math.atan(tangent_slope))
            
            # 创建旋转字符（按旋转后实际尺寸居中粘贴）
            rotated = self._create_rotated_char_image(
                char, rotation_angle,
                fill_color, stroke_color, stroke_width, shadow
            )
            paste_x = int(current_x + char_widths[i] / 2 - rotated.width // 2)
            paste_y = int(y - rotated.height // 2)
            text_layer.paste(rotated, (paste_x, paste_y), rotated)
            
            current_x += char_widths[i]
        
        # 合成
        self.image = Image.alpha_composite(self.image, text_layer)
        print(f"Generated {char_count} characters on wave")
        
        return {
            "status": "success",
            "pathType": "wave",
            "charCount": char_count,
            "waveAmplitude": amplitude,
            "waveFrequency": frequency
        }
    
    def _render_line(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        直线文字 - 水平排列
        
        规范参数：
        - text: 文字内容
        - left/x: X 坐标
        - top/y: Y 坐标
        - charSpacing: 字间距
        - textAlign: 对齐方式 left/center/right
        - offsetX/offsetY: 位置偏移
        """
        text = config.get("text", "")
        if not text:
            return {"status": "error", "message": "No text provided"}
        
        # 获取位置参数
        x = config.get("left") or config.get("x") or config.get("centerX") or config.get("center_x")
        y = config.get("top") or config.get("y") or config.get("centerY") or config.get("center_y")
        
        # 位置配置（嵌套格式）
        position = config.get("position", {})
        if position:
            x = position.get("x") or position.get("center_x") or x
            y = position.get("y") or position.get("center_y") or y
        
        # 默认居中
        if x is None:
            x = self.canvas_width // 2
        if y is None:
            y = self.canvas_height // 2
        
        # 偏移
        offset_x = config.get("offsetX") or config.get("offset_x") or 0
        offset_y = config.get("offsetY") or config.get("offset_y") or 0
        
        transform = config.get("transform", {})
        if transform:
            offset_x = transform.get("offset_x", offset_x)
            offset_y = transform.get("offset_y", offset_y)
        
        x += offset_x
        y += offset_y
        
        # 字间距和对齐
        char_spacing = config.get("charSpacing") or config.get("letterSpacing") or config.get("letter_spacing") or 0
        text_align = config.get("textAlign") or config.get("text_align") or "center"
        
        # 样式参数
        fill_color = self._get_color(config)
        stroke_color, stroke_width = self._get_stroke(config)
        shadow = self._get_shadow(config)
        
        print(f"Line text: \"{text}\" at ({x}, {y}), align: {text_align}")
        
        # 计算文字总宽度
        total_width = 0
        char_widths = []
        for char in text:
            bbox = self._get_char_bbox(char)
            w = bbox[2] - bbox[0] + char_spacing
            char_widths.append(w)
            total_width += w
        
        # 去掉最后一个字符的间距
        total_width -= char_spacing
        
        # 获取文字高度
        bbox = self._get_char_bbox(text[0])
        char_height = bbox[3] - bbox[1]
        
        # 根据对齐方式计算起始 X
        if text_align == "center":
            start_x = x - total_width / 2
        elif text_align == "right":
            start_x = x - total_width
        else:  # left
            start_x = x
        
        # 绘制
        draw = ImageDraw.Draw(self.image)
        
        current_x = start_x
        for i, char in enumerate(text):
            bbox = self._get_char_bbox(char)
            char_y = int(y - char_height / 2 - bbox[1])
            
            self._draw_char_with_effects(
                draw, char, int(current_x), char_y,
                fill_color, stroke_color, stroke_width, shadow
            )
            
            current_x += char_widths[i]
        
        print(f"Generated {len(text)} characters on line")
        
        return {
            "status": "success",
            "pathType": "line",
            "charCount": len(text),
            "textAlign": text_align
        }
    
    def save(self, output_path: str) -> None:
        """保存结果"""
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        
        self.image.save(output_path)
        print(f"Saved: {output_path}")


def main():
    # 检查调用来源（推荐通过 orchestrate.py --step text 调用）
    check_and_warn("text-layout", "python orchestrate.py --step text --session-id <session_id>")
    
    parser = argparse.ArgumentParser(
        description="路径文字渲染器 - 按照 TEXT_LAYOUT_SPEC.md 规范实现"
    )
    parser.add_argument("--config", "-c", required=True, help="JSON 配置文件路径")
    parser.add_argument("--output-dir", help="输出目录（使用命名规范: layout_{NNN}.png）")
    
    args = parser.parse_args()
    
    # 读取配置
    with open(args.config, "r", encoding="utf-8") as f:
        config = json.load(f)
    
    # 创建渲染器（用于预处理配置）
    renderer = PathTextRenderer()
    
    # 预处理：将嵌套配置转换为扁平配置
    normalized = renderer._normalize_config(config)
    
    # 验证必需参数（使用原始和规范化后的配置）
    input_path = config.get("inputImage") or config.get("input")
    output_path = config.get("outputPath") or config.get("output")
    
    # text 可能是字符串或对象，使用规范化后的值
    text = normalized.get("text")
    
    if not input_path:
        print("Error: inputImage is required in config")
        sys.exit(1)
    if not text:
        print("Error: text is required in config (can be string or {default: string})")
        sys.exit(1)
    
    # 处理输出路径（NAMING_SPEC v2.0）
    seq = None
    if args.output_dir:
        # 使用命名规范：layout_{NNN}.png（不覆盖模式）
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        seq = PathHelper.get_next_seq(output_dir, "layout")
        output_filename = PathHelper.step_result_filename("layout", seq)
        output_path = str(output_dir / output_filename)
    elif not output_path:
        print("Error: outputPath is required in config (or use --output-dir)")
        sys.exit(1)
    
    # 加载图片
    renderer.load_image(input_path)
    
    # === 自动缩放逻辑（在加载字体之前）===
    design_canvas_size = config.get("designCanvasSize") or config.get("design_canvas_size")
    scale_factor = 1.0
    if design_canvas_size:
        if isinstance(design_canvas_size, (list, tuple)):
            design_width, design_height = design_canvas_size[0], design_canvas_size[1]
        elif isinstance(design_canvas_size, dict):
            design_width = design_canvas_size.get("width", 1024)
            design_height = design_canvas_size.get("height", 1024)
        else:
            design_width = design_height = int(design_canvas_size)
        
        # 计算缩放比例（以短边为准）
        design_short = min(design_width, design_height)
        actual_short = min(renderer.canvas_width, renderer.canvas_height)
        scale_factor = actual_short / design_short
        
        if abs(scale_factor - 1.0) > 0.01:
            print(f"Auto-scaling: design={design_width}x{design_height}, actual={renderer.canvas_width}x{renderer.canvas_height}, factor={scale_factor:.3f}")
    
    # 加载字体（应用缩放后的字号）
    font_path = normalized.get("fontFamily")
    font_size = normalized.get("fontSize") or 24
    if scale_factor != 1.0:
        original_font_size = font_size
        font_size = int(font_size * scale_factor)
        print(f"  fontSize: {original_font_size} -> {font_size}")
        # 更新 normalized 和 config，供 render() 使用
        normalized["fontSize"] = font_size
        config["fontSize"] = font_size
        
        # 缩放中心点
        if normalized.get("centerX") and normalized["centerX"] > 100:
            original_x = normalized["centerX"]
            normalized["centerX"] = int(original_x * scale_factor)
            config["centerX"] = normalized["centerX"]
            print(f"  centerX: {original_x} -> {normalized['centerX']}")
        if normalized.get("centerY") and normalized["centerY"] > 100:
            original_y = normalized["centerY"]
            normalized["centerY"] = int(original_y * scale_factor)
            config["centerY"] = normalized["centerY"]
            print(f"  centerY: {original_y} -> {normalized['centerY']}")
    
    renderer.load_font(font_path, int(font_size))
    
    # 渲染（传入已缩放的配置）
    result = renderer.render(config)
    
    # 保存
    renderer.save(output_path)
    
    # 输出结果
    result["output"] = output_path
    result["seq"] = seq
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
