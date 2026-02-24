#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Layer Composition - 图层合成脚本

将主体合成到背景上，处理多主体布局

遵循 NAMING_SPEC v2.0:
- 使用 --output-dir 时自动生成递增文件名: compose_{NNN}.png
- 每次执行生成新文件，不覆盖已有文件
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.logger import get_logger
from lib.utils.path_helper import PathHelper
from lib.utils.call_trace import check_and_warn

logger = get_logger(__name__)


def load_template_config(project_root: Path, template_id: str, mode: str) -> Tuple[Dict[str, Any], Path]:
    """
    加载模板配置（base config + variant），返回合并后的 config 与模板目录。
    先迁移为统一 Layer 格式，再合并 variant。
    """
    # 优先从 registry 解析路径
    try:
        from engine.registry_manager import get_template_entry
        entry = get_template_entry(template_id)
        if entry:
            template_dir = project_root / entry["path"]
        else:
            template_dir = project_root / "templates" / template_id
    except Exception:
        template_dir = project_root / "templates" / template_id

    config_path = template_dir / "config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Template config not found: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))

    # 迁移为统一 layers[] 格式
    try:
        from engine.template_migrator import migrate
        config = migrate(config)
    except Exception:
        pass

    variant_path = template_dir / "variants" / f"{mode}.json"
    if variant_path.exists():
        variant = json.loads(variant_path.read_text(encoding="utf-8"))
        if "layout" in variant:
            if "layout" not in config:
                config["layout"] = {}
            config["layout"].update(variant["layout"])
    return config, template_dir


class LayerComposer:
    """图层合成器"""
    
    def __init__(self):
        self.background = None
        self.subjects = []
        self.canvas_size = (1024, 1024)
        self.template_dir = None  # 使用模板时用于解析相对路径
        
    def load_background(self, path: Path):
        """加载背景图"""
        try:
            from PIL import Image
            self.background = Image.open(path).convert("RGBA")
            self.canvas_size = self.background.size
            logger.info(f"Loaded background: {path}, size: {self.canvas_size}")
        except Exception as e:
            logger.error(f"Failed to load background: {e}")
            raise
    
    def fit_background(self, target_size: Tuple[int, int], fit_mode: str = "cover"):
        """
        将背景图调整到目标尺寸
        
        Args:
            target_size: 目标尺寸 (width, height)
            fit_mode: 适应模式
                - "cover": 覆盖（裁剪填充，保持比例）
                - "contain": 包含（缩放适应，可能有边距）
                - "none": 不调整
        """
        if fit_mode == "none" or self.background is None:
            return
        
        from PIL import Image
        
        src_w, src_h = self.background.size
        dst_w, dst_h = target_size
        
        if fit_mode == "cover":
            # 计算缩放比例（取较大值以覆盖目标区域）
            scale = max(dst_w / src_w, dst_h / src_h)
            new_w = int(src_w * scale)
            new_h = int(src_h * scale)
            
            # 缩放
            resized = self.background.resize((new_w, new_h), Image.Resampling.LANCZOS)
            
            # 居中裁剪
            left = (new_w - dst_w) // 2
            top = (new_h - dst_h) // 2
            self.background = resized.crop((left, top, left + dst_w, top + dst_h))
            
        elif fit_mode == "contain":
            # 计算缩放比例（取较小值以完全包含）
            scale = min(dst_w / src_w, dst_h / src_h)
            new_w = int(src_w * scale)
            new_h = int(src_h * scale)
            
            # 缩放
            resized = self.background.resize((new_w, new_h), Image.Resampling.LANCZOS)
            
            # 居中放置在目标尺寸画布上
            canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
            paste_x = (dst_w - new_w) // 2
            paste_y = (dst_h - new_h) // 2
            canvas.paste(resized, (paste_x, paste_y))
            self.background = canvas
        
        self.canvas_size = target_size
        logger.info(f"Background fitted: {fit_mode} from {(src_w, src_h)} to {target_size}")
            
    def load_subjects(self, paths: List[Path]):
        """加载主体图"""
        from PIL import Image
        self.subjects = []
        for path in paths:
            try:
                img = Image.open(path).convert("RGBA")
                self.subjects.append({
                    "path": path,
                    "image": img,
                    "size": img.size
                })
                logger.info(f"Loaded subject: {path}, size: {img.size}")
            except Exception as e:
                logger.error(f"Failed to load subject {path}: {e}")
                
    def calculate_visual_area(self, image) -> int:
        """计算视觉面积（非透明像素数）"""
        try:
            import numpy as np
            alpha = np.array(image.split()[-1])
            return int(np.sum(alpha > 128))
        except Exception:
            return image.size[0] * image.size[1]
    
    def get_content_bbox(self, image) -> Optional[Tuple[int, int, int, int]]:
        """
        获取图片中非透明区域的边界框
        
        Args:
            image: PIL Image (RGBA)
        
        Returns:
            (left, top, right, bottom) 或 None（全透明）
        """
        import numpy as np
        
        # 获取 alpha 通道
        if image.mode != 'RGBA':
            return (0, 0, image.size[0], image.size[1])
        
        alpha = np.array(image.split()[-1])
        
        # 找到非透明像素（alpha > 10 视为有内容）
        rows = np.any(alpha > 10, axis=1)
        cols = np.any(alpha > 10, axis=0)
        
        if not rows.any() or not cols.any():
            return None  # 全透明
        
        top, bottom = np.where(rows)[0][[0, -1]]
        left, right = np.where(cols)[0][[0, -1]]
        
        return (int(left), int(top), int(right) + 1, int(bottom) + 1)
    
    def get_content_size(self, image) -> Tuple[int, int]:
        """
        获取图片中实际内容（非透明区域）的尺寸
        
        Returns:
            (width, height) 实际内容尺寸
        """
        bbox = self.get_content_bbox(image)
        if bbox is None:
            return image.size
        
        left, top, right, bottom = bbox
        return (right - left, bottom - top)
            
    def normalize_visual_areas(self) -> List[float]:
        """归一化视觉面积，返回各主体的调整系数"""
        if len(self.subjects) <= 1:
            return [1.0]
            
        areas = [self.calculate_visual_area(s["image"]) for s in self.subjects]
        avg_area = sum(areas) / len(areas)
        
        factors = []
        for area in areas:
            if area > 0:
                factor = (avg_area / area) ** 0.5
                factor = max(0.75, min(1.25, factor))  # clamp
            else:
                factor = 1.0
            factors.append(factor)
            
        logger.info(f"Visual area factors: {factors}")
        return factors
    
    def analyze_subject(self, subject_index: int = 0, safe_area_percent: float = 0.65) -> Dict[str, Any]:
        """
        分析主体特征，为 Agent 提供决策依据
        
        Args:
            subject_index: 主体索引
            safe_area_percent: 安全区域占画布的比例（主体应该在这个范围内）
            
        Returns:
            {
                "content_size": (w, h),           # 实际内容尺寸
                "content_bbox": (l, t, r, b),     # 内容边界框
                "aspect_ratio": float,            # 宽高比
                "shape_type": str,                # "tall"(竖长)/"wide"(扁平)/"square"(方形)
                "recommended_scale": float,       # 建议的 scale 值
                "max_safe_scale": float,          # 不超出安全区域的最大 scale
                "analysis": str                   # 分析说明
            }
        """
        if subject_index >= len(self.subjects):
            return {"error": f"Subject index {subject_index} out of range"}
        
        subject = self.subjects[subject_index]
        img = subject["image"]
        
        # 获取内容边界
        content_bbox = self.get_content_bbox(img)
        if content_bbox:
            content_w = content_bbox[2] - content_bbox[0]
            content_h = content_bbox[3] - content_bbox[1]
        else:
            content_w, content_h = img.size
        
        # 计算宽高比
        aspect_ratio = content_w / content_h if content_h > 0 else 1.0
        
        # 判断形状类型
        if aspect_ratio > 1.15:
            shape_type = "wide"  # 扁平
        elif aspect_ratio < 0.85:
            shape_type = "tall"  # 竖长
        else:
            shape_type = "square"  # 方形
        
        # 计算安全区域尺寸
        canvas_short = min(self.canvas_size)
        safe_dim = canvas_short * safe_area_percent
        
        # 计算不超出安全区域的最大 scale
        # scale 定义：主体最长边 = canvas_short * scale
        # 要保证主体完全在安全区域内，需要宽和高都不超过 safe_dim
        max_scale_by_width = safe_dim / content_w if content_w > 0 else 1.0
        max_scale_by_height = safe_dim / content_h if content_h > 0 else 1.0
        
        # 因为 scale 是基于最长边的，所以转换一下
        # target_dim = canvas_short * scale
        # scale_factor = target_dim / max(content_w, content_h)
        # final_w = content_w * scale_factor = content_w * canvas_short * scale / max(content_w, content_h)
        # 要求 final_w <= safe_dim
        # 即 content_w * canvas_short * scale / max(content_w, content_h) <= safe_dim
        # scale <= safe_dim * max(content_w, content_h) / (content_w * canvas_short)
        
        max_content_dim = max(content_w, content_h)
        max_safe_scale_w = (safe_dim * max_content_dim) / (content_w * canvas_short) if content_w > 0 else 1.0
        max_safe_scale_h = (safe_dim * max_content_dim) / (content_h * canvas_short) if content_h > 0 else 1.0
        max_safe_scale = min(max_safe_scale_w, max_safe_scale_h)
        
        # 建议 scale：取安全值的 90%，留一些余量
        recommended_scale = max_safe_scale * 0.90
        
        # 生成分析说明
        analysis_parts = []
        analysis_parts.append(f"内容尺寸: {content_w}x{content_h}px")
        analysis_parts.append(f"形状类型: {shape_type}")
        analysis_parts.append(f"宽高比: {aspect_ratio:.2f}")
        analysis_parts.append(f"安全区域: {safe_dim:.0f}px ({safe_area_percent*100:.0f}%)")
        analysis_parts.append(f"最大安全scale: {max_safe_scale:.3f}")
        analysis_parts.append(f"建议scale: {recommended_scale:.3f}")
        
        if shape_type == "tall":
            analysis_parts.append("⚠️ 竖长形状（如有尖耳朵），需要较小的 scale 避免超出")
        elif shape_type == "wide":
            analysis_parts.append("扁平形状，可以使用较大的 scale")
        
        return {
            "content_size": (content_w, content_h),
            "content_bbox": content_bbox,
            "aspect_ratio": round(aspect_ratio, 3),
            "shape_type": shape_type,
            "recommended_scale": round(recommended_scale, 3),
            "max_safe_scale": round(max_safe_scale, 3),
            "safe_area_dim": round(safe_dim, 1),
            "canvas_size": self.canvas_size,
            "analysis": " | ".join(analysis_parts)
        }
        
    def compose(
        self,
        scales: List[float] = None,
        anchors: List[Tuple[float, float]] = None,
        rotations: List[float] = None,
        flips: List[Dict[str, bool]] = None,
        opacities: List[float] = None,
        z_indices: List[int] = None,
        use_template_config: bool = False,
        base_canvas: Any = None
    ) -> Any:
        """
        执行合成
        
        Args:
            scales: 各主体缩放比例
            anchors: 各主体锚点位置 (x, y)，范围 0-1
            rotations: 各主体旋转角度（度），正值顺时针
            flips: 各主体翻转配置 {"horizontal": bool, "vertical": bool}
            opacities: 各主体透明度，范围 0-1
            z_indices: 各主体图层顺序，数值越大越靠上
            use_template_config: 是否使用模板配置（跳过自动调整）
            base_canvas: 可选，作为底图（已含 background 或 background+frame），主体将叠在此图上
        """
        from PIL import Image
        
        if self.background is None:
            raise ValueError("Background not loaded")
            
        if not self.subjects:
            raise ValueError("No subjects loaded")
            
        # 创建画布：若提供 base_canvas（如已叠好 frame）则用其副本，否则用背景副本
        canvas = (base_canvas.copy() if base_canvas is not None else self.background.copy())
        
        # 默认参数
        num_subjects = len(self.subjects)
        if scales is None:
            scales = self._get_default_scales(num_subjects)
        if anchors is None:
            anchors = self._get_default_anchors(num_subjects)
        if rotations is None:
            rotations = [0.0] * num_subjects
        if flips is None:
            flips = [{"horizontal": False, "vertical": False}] * num_subjects
        if opacities is None:
            opacities = [1.0] * num_subjects
        if z_indices is None:
            z_indices = list(range(num_subjects))
            
        # 视觉面积归一化（除非使用模板配置）
        if not use_template_config:
            factors = self.normalize_visual_areas()
            scales = [s * f for s, f in zip(scales, factors)]
            # 限制最终 scale
            scales = [max(0.1, min(0.6, s)) for s in scales]
        
        # 按 z_index 排序（数值越小越先绘制，即在底层）
        sorted_indices = sorted(range(num_subjects), key=lambda i: z_indices[i] if i < len(z_indices) else 0)
        logger.info(f"Composition order by z_index: {sorted_indices}")
            
        # 按 z_index 顺序合成各主体
        for i in sorted_indices:
            subject = self.subjects[i]
            scale = scales[i] if i < len(scales) else 0.3
            anchor = anchors[i] if i < len(anchors) else (0.5, 0.5)
            rotation = rotations[i] if i < len(rotations) else 0.0
            flip = flips[i] if i < len(flips) else {"horizontal": False, "vertical": False}
            opacity = opacities[i] if i < len(opacities) else 1.0
            z_index = z_indices[i] if i < len(z_indices) else i
            
            img = subject["image"].copy()  # 复制以避免修改原图
            
            # 1. 应用翻转
            if flip.get("horizontal", False):
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                logger.info(f"Subject {i}: applied horizontal flip")
            if flip.get("vertical", False):
                img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                logger.info(f"Subject {i}: applied vertical flip")
            
            # 2. 获取实际内容尺寸（剔除透明区域）
            content_bbox = self.get_content_bbox(img)
            if content_bbox:
                content_w = content_bbox[2] - content_bbox[0]
                content_h = content_bbox[3] - content_bbox[1]
            else:
                content_w, content_h = img.size
            
            logger.info(f"Subject {i}: image_size={img.size}, content_size=({content_w}, {content_h})")
            
            # 3. 目标尺寸基于画布短边
            target_dim = int(min(self.canvas_size) * scale)
            
            # 4. 基于实际内容计算缩放因子（保持宽高比）
            scale_factor = target_dim / max(content_w, content_h)
            
            # 5. 缩放整张图片（包括透明区域）
            new_w = int(img.size[0] * scale_factor)
            new_h = int(img.size[1] * scale_factor)
            new_size = (new_w, new_h)
            scaled = img.resize(new_size, Image.Resampling.LANCZOS)
            
            # 6. 应用旋转（围绕主体内容中心，而非图像几何中心）
            if rotation != 0:
                # 计算主体内容中心（缩放后坐标），作为旋转圆心
                if content_bbox:
                    rot_center_x = (content_bbox[0] + content_bbox[2]) / 2 * scale_factor
                    rot_center_y = (content_bbox[1] + content_bbox[3]) / 2 * scale_factor
                    rot_center = (rot_center_x, rot_center_y)
                else:
                    rot_center = (scaled.size[0] / 2, scaled.size[1] / 2)
                scaled = scaled.rotate(
                    -rotation,  # PIL 旋转方向为逆时针，取反使其为顺时针
                    expand=True,
                    resample=Image.Resampling.BICUBIC,
                    center=rot_center
                )
                logger.info(f"Subject {i}: applied rotation {rotation}° around content center {rot_center}, new size: {scaled.size}")
            
            # 7. 应用透明度
            if opacity < 1.0:
                # 调整 alpha 通道
                r, g, b, a = scaled.split()
                a = a.point(lambda x: int(x * opacity))
                scaled = Image.merge('RGBA', (r, g, b, a))
                logger.info(f"Subject {i}: applied opacity {opacity}")
            
            # 8. 计算内容中心对齐锚点
            # 注意：如果有旋转，scaled 的尺寸可能已改变
            if content_bbox and rotation == 0:
                content_center_x = (content_bbox[0] + content_bbox[2]) / 2 * scale_factor
                content_center_y = (content_bbox[1] + content_bbox[3]) / 2 * scale_factor
            else:
                # 旋转后使用图像中心
                content_center_x = scaled.size[0] / 2
                content_center_y = scaled.size[1] / 2
            
            anchor_x = self.canvas_size[0] * anchor[0]
            anchor_y = self.canvas_size[1] * anchor[1]
            pos_x = int(anchor_x - content_center_x)
            pos_y = int(anchor_y - content_center_y)
            
            # 9. 粘贴（允许透明区域溢出画布）
            canvas.paste(scaled, (pos_x, pos_y), scaled)
            logger.info(f"Placed subject {i}: scale={scale:.2f}, rotation={rotation}°, "
                       f"opacity={opacity}, z_index={z_index}, pos=({pos_x}, {pos_y})")
            
        return canvas

    def apply_frame_and_decorations(self, canvas: Any, config: Dict[str, Any], template_dir: Path) -> Any:
        """
        按 config.layers 顺序叠加装饰与 frame。
        统一 Layer 格式（layers[]）使用 LayerRenderer；legacy 格式保持兼容。
        """
        layers_cfg = config.get("layers", {})
        canvas_size = self.canvas_size

        # 统一 Layer 格式：layers 为数组，使用 engine.layer_renderer
        if isinstance(layers_cfg, list):
            try:
                from engine.layer_renderer import render_layer
                frame_below = config.get("_frame_below_subjects", False)
                subject_z_min = 3
                if frame_below:
                    non_bg = [l for l in layers_cfg if isinstance(l, dict) and l.get("type") != "background" and l.get("z_index", 99) < subject_z_min]
                else:
                    non_bg = [l for l in layers_cfg if isinstance(l, dict) and l.get("type") != "background" and l.get("z_index", 0) >= subject_z_min]
                for layer in sorted(non_bg, key=lambda x: x.get("z_index", 0)):
                    canvas = render_layer(canvas, layer, template_dir, canvas_size)
            except Exception as e:
                logger.warning(f"Unified layer render failed: {e}")
            return canvas

        # Legacy 格式：layers 为对象
        from PIL import Image
        w, h = canvas_size
        short = min(w, h)

        # 1. 装饰元素
        decorations = layers_cfg.get("decorations") or []
        for deco in sorted(decorations, key=lambda d: d.get("z_index", 0)):
            if deco.get("enabled", True) is False:
                continue
            path = template_dir / deco.get("path", "")
            if not path.exists():
                logger.warning(f"Decoration image not found: {path}")
                continue
            try:
                img = Image.open(path).convert("RGBA")
            except Exception as e:
                logger.warning(f"Failed to load decoration {path}: {e}")
                continue
            scale = deco.get("scale", 1.0)
            anchor = deco.get("anchor", [0.5, 0.5])
            rotation = deco.get("rotation", 0)
            opacity = deco.get("opacity", 1.0)
            # 尺寸：按画布短边比例
            size = int(short * scale)
            if size < 1:
                size = 1
            img = img.resize((size, size), Image.Resampling.LANCZOS)
            if rotation != 0:
                img = img.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC)
            if opacity < 1.0:
                r, g, b, a = img.split()
                a = a.point(lambda x: int(x * opacity))
                img = Image.merge("RGBA", (r, g, b, a))
            px = int(w * anchor[0] - img.size[0] / 2)
            py = int(h * anchor[1] - img.size[1] / 2)
            canvas.paste(img, (px, py), img)
            logger.info(f"Pasted decoration {deco.get('id', path.name)} at ({px}, {py})")

        # 2. Frame 框：先按比例缩小到合适尺寸，再按规定位置放置
        frame_cfg = layers_cfg.get("frame") or {}
        if frame_cfg.get("enabled", True) and frame_cfg.get("path"):
            path = template_dir / frame_cfg["path"]
            if path.exists():
                try:
                    frame_img = Image.open(path).convert("RGBA")
                except Exception as e:
                    logger.warning(f"Failed to load frame {path}: {e}")
                else:
                    anchor = frame_cfg.get("anchor", [0.5, 0.5])
                    fw, fh = frame_img.size
                    scale = frame_cfg.get("scale", 1.0)
                    tw, th = int(fw * scale), int(fh * scale)
                    # 若配置了 max_canvas_ratio：装饰层最长边不超过画布短边的该比例，先缩到“合适比例”
                    max_ratio = frame_cfg.get("max_canvas_ratio")
                    if max_ratio is not None and max_ratio > 0:
                        max_side = int(short * float(max_ratio))
                        if max(tw, th) > max_side:
                            r = max_side / max(tw, th)
                            tw, th = int(tw * r), int(th * r)
                            logger.info(f"Frame capped by max_canvas_ratio={max_ratio} -> ({tw}, {th})")
                    if tw > w or th > h:
                        fit_scale = min(w / tw, h / th)
                        tw, th = int(tw * fit_scale), int(th * fit_scale)
                    if tw != fw or th != fh:
                        frame_img = frame_img.resize((tw, th), Image.Resampling.LANCZOS)
                    px = int(w * anchor[0] - tw / 2)
                    py = int(h * anchor[1] - th / 2)
                    canvas.paste(frame_img, (px, py), frame_img)
                    logger.info(f"Pasted frame at ({px}, {py}) size ({tw}, {th})")
            else:
                logger.warning(f"Frame image not found: {path}")

        return canvas
        
    def _get_default_scales(self, num: int) -> List[float]:
        """获取默认缩放比例"""
        defaults = {
            1: [0.45],
            2: [0.28, 0.32],
            3: [0.25, 0.28, 0.25]
        }
        return defaults.get(num, [0.3] * num)
        
    def _get_default_anchors(self, num: int) -> List[Tuple[float, float]]:
        """获取默认锚点"""
        defaults = {
            1: [(0.5, 0.5)],
            2: [(0.36, 0.5), (0.64, 0.5)],
            3: [(0.25, 0.5), (0.5, 0.45), (0.75, 0.5)]
        }
        return defaults.get(num, [(0.5, 0.5)] * num)
    
    def validate_params(
        self,
        subject_config: Dict[str, Any],
        scale: float,
        anchor: Tuple[float, float]
    ) -> Dict[str, Any]:
        """
        验证参数是否在约束范围内
        
        Args:
            subject_config: 主体配置，包含 scale_range 和 anchor_bounds
            scale: 当前缩放值
            anchor: 当前锚点位置 (x, y)
            
        Returns:
            {
                "valid": bool,
                "warnings": List[str],
                "adjusted_scale": float,  # 如果超出范围，返回调整后的值
                "adjusted_anchor": Tuple[float, float]  # 如果超出范围，返回调整后的值
            }
        """
        warnings = []
        adjusted_scale = scale
        adjusted_anchor = anchor
        
        # 验证 scale_range
        scale_range = subject_config.get("scale_range", [0.1, 1.0])
        if isinstance(scale_range, list) and len(scale_range) >= 2:
            min_scale, max_scale = scale_range[0], scale_range[1]
            if scale < min_scale:
                warnings.append(f"scale {scale:.2f} below minimum {min_scale}, clamped")
                adjusted_scale = min_scale
            elif scale > max_scale:
                warnings.append(f"scale {scale:.2f} above maximum {max_scale}, clamped")
                adjusted_scale = max_scale
        
        # 验证 anchor_bounds
        anchor_bounds = subject_config.get("anchor_bounds", {})
        if anchor_bounds:
            x_range = anchor_bounds.get("x", [0, 1])
            y_range = anchor_bounds.get("y", [0, 1])
            
            ax, ay = anchor
            adjusted_ax, adjusted_ay = ax, ay
            
            if isinstance(x_range, list) and len(x_range) >= 2:
                if ax < x_range[0]:
                    warnings.append(f"anchor_x {ax:.2f} below minimum {x_range[0]}, clamped")
                    adjusted_ax = x_range[0]
                elif ax > x_range[1]:
                    warnings.append(f"anchor_x {ax:.2f} above maximum {x_range[1]}, clamped")
                    adjusted_ax = x_range[1]
            
            if isinstance(y_range, list) and len(y_range) >= 2:
                if ay < y_range[0]:
                    warnings.append(f"anchor_y {ay:.2f} below minimum {y_range[0]}, clamped")
                    adjusted_ay = y_range[0]
                elif ay > y_range[1]:
                    warnings.append(f"anchor_y {ay:.2f} above maximum {y_range[1]}, clamped")
                    adjusted_ay = y_range[1]
            
            adjusted_anchor = (adjusted_ax, adjusted_ay)
        
        # 输出警告
        for w in warnings:
            logger.warning(f"[Constraint Validation] {w}")
        
        return {
            "valid": len(warnings) == 0,
            "warnings": warnings,
            "adjusted_scale": adjusted_scale,
            "adjusted_anchor": adjusted_anchor
        }
    
    def compose_with_validation(
        self,
        subject_configs: List[Dict[str, Any]],
        scales: List[float] = None,
        anchors: List[Tuple[float, float]] = None,
        rotations: List[float] = None,
        flips: List[Dict[str, bool]] = None,
        opacities: List[float] = None,
        z_indices: List[int] = None,
        use_template_config: bool = False,
        auto_clamp: bool = True
    ) -> Tuple[Any, List[Dict]]:
        """
        带约束验证的合成
        
        Args:
            subject_configs: 各主体的配置，包含 scale_range, anchor_bounds 等
            auto_clamp: 如果参数超出范围，是否自动调整
            
        Returns:
            (result_image, validation_results)
        """
        num_subjects = len(self.subjects)
        
        # 默认参数
        if scales is None:
            scales = self._get_default_scales(num_subjects)
        if anchors is None:
            anchors = self._get_default_anchors(num_subjects)
        
        # 验证并调整参数
        validation_results = []
        adjusted_scales = list(scales)
        adjusted_anchors = list(anchors)
        
        for i in range(min(num_subjects, len(subject_configs))):
            config = subject_configs[i] if i < len(subject_configs) else {}
            scale = scales[i] if i < len(scales) else 0.3
            anchor = anchors[i] if i < len(anchors) else (0.5, 0.5)
            
            result = self.validate_params(config, scale, anchor)
            validation_results.append(result)
            
            if auto_clamp:
                adjusted_scales[i] = result["adjusted_scale"]
                adjusted_anchors[i] = result["adjusted_anchor"]
        
        # 执行合成
        image = self.compose(
            scales=adjusted_scales,
            anchors=adjusted_anchors,
            rotations=rotations,
            flips=flips,
            opacities=opacities,
            z_indices=z_indices,
            use_template_config=use_template_config
        )
        
        return image, validation_results
        
    def save(self, output_path: Path):
        """保存结果"""
        # compose 返回的是 PIL Image，这里需要先调用 compose
        raise NotImplementedError("Call compose() first, then save the result")


def parse_anchor(s: str) -> Tuple[float, float]:
    """解析锚点字符串 "0.5,0.5" -> (0.5, 0.5)"""
    parts = s.split(",")
    return (float(parts[0]), float(parts[1]))


def parse_flip(s: str) -> Dict[str, bool]:
    """解析翻转字符串 "h", "v", "hv", "none" -> {"horizontal": bool, "vertical": bool}"""
    s = s.lower()
    return {
        "horizontal": "h" in s,
        "vertical": "v" in s
    }


def main():
    # 检查调用来源（推荐通过 orchestrate.py --step compose 调用）
    check_and_warn("layer-composition", "python orchestrate.py --step compose --session-id <session_id>")
    
    parser = argparse.ArgumentParser(description="Layer Composition (NAMING_SPEC v2.0)")
    parser.add_argument("--subjects", nargs="+", required=True, help="Subject image files")
    parser.add_argument("--background", help="Background image file (optional when --template and --mode are set)")
    parser.add_argument("--output", help="Output file path (ignores naming spec)")
    parser.add_argument("--output-dir", help="Output directory (uses naming spec: compose_{NNN}.png)")
    parser.add_argument("--scales", nargs="*", type=float, help="Scale values (0-1)")
    parser.add_argument("--anchors", nargs="*", help="Anchor values (x,y), e.g. 0.5,0.5")
    parser.add_argument("--rotations", nargs="*", type=float, help="Rotation angles in degrees")
    parser.add_argument("--flips", nargs="*", help="Flip flags: h (horizontal), v (vertical), hv (both), none")
    parser.add_argument("--opacities", nargs="*", type=float, help="Opacity values (0-1)")
    parser.add_argument("--z-indices", nargs="*", type=int, help="Z-index for layer ordering (higher = on top)")
    parser.add_argument("--template", help="Template ID for loading config")
    parser.add_argument("--mode", help="Layout mode (single/double/triple)")
    parser.add_argument("--use-template-config", action="store_true", help="Use template config exactly")
    # canvas 和 fit 参数
    parser.add_argument("--canvas-size", nargs=2, type=int, metavar=("W", "H"),
                       help="Target canvas size (width height), e.g. --canvas-size 1024 1024")
    parser.add_argument("--fit", choices=["cover", "contain", "none"], default="none",
                       help="Background fit mode: cover (crop to fill), contain (scale to fit), none")
    # 分析模式
    parser.add_argument("--analyze", action="store_true", 
                       help="Analyze subjects and output recommended scale values (no composition)")
    parser.add_argument("--safe-area", type=float, default=0.65,
                       help="Safe area percentage (0-1) for analysis, default 0.65 (65%%)")
    
    args = parser.parse_args()

    # 必须提供背景图，或通过模板 config 提供（--template + --mode）
    use_template_config = bool(args.template and args.mode)
    if not args.background and not use_template_config:
        parser.error("Either --background or both --template and --mode are required")
    if args.background and use_template_config:
        # 同时提供时以命令行背景为准，但仍用 config 的 canvas/fit/frame/decorations
        pass

    merged_config = None
    template_dir = None
    if use_template_config:
        try:
            merged_config, template_dir = load_template_config(PROJECT_ROOT, args.template, args.mode)
        except Exception as e:
            logger.error(f"Failed to load template config: {e}")
            sys.exit(1)
    
    composer = LayerComposer()
    
    # 加载背景：来自 config 或命令行
    if args.background:
        composer.load_background(Path(args.background))
    else:
        layers = merged_config.get("layers") or {}
        bg_layer = layers.get("background", {}) if isinstance(layers, dict) else next((l for l in layers if isinstance(l, dict) and l.get("type") == "background"), None)
        bg_path_str = bg_layer.get("path") if bg_layer else None
        if not bg_path_str:
            logger.error("Background path not found in config")
            sys.exit(1)
        bg_path = (template_dir / bg_path_str).resolve()
        if not bg_path.exists():
            logger.error(f"Background not found: {bg_path}")
            sys.exit(1)
        composer.load_background(bg_path)

    # 画布与 fit：优先用 config（模板模式），否则用命令行
    canvas_size = args.canvas_size
    fit_mode = args.fit
    if merged_config:
        canvas_cfg = merged_config.get("canvas", {})
        if canvas_cfg:
            canvas_size = (canvas_cfg.get("width", 1024), canvas_cfg.get("height", 1024))
        layers = merged_config.get("layers") or {}
        bg_layer = layers.get("background", {}) if isinstance(layers, dict) else next((l for l in layers if isinstance(l, dict) and l.get("type") == "background"), {})
        if bg_layer:
            fit_mode = bg_layer.get("fit") or bg_layer.get("fit_mode") or fit_mode
    if canvas_size:
        composer.fit_background(tuple(canvas_size), fit_mode or "none")
    
    composer.load_subjects([Path(s) for s in args.subjects])
    
    # === 分析模式 ===
    if args.analyze:
        analyses = []
        for i in range(len(composer.subjects)):
            analysis = composer.analyze_subject(i, args.safe_area)
            analysis["subject_index"] = i
            analysis["subject_path"] = str(args.subjects[i])
            analyses.append(analysis)
        
        print(json.dumps({
            "status": "analysis",
            "canvas_size": composer.canvas_size,
            "safe_area_percent": args.safe_area,
            "subjects": analyses,
            "agent_guidance": {
                "使用建议": "根据 recommended_scale 值设置 --scales 参数",
                "注意事项": "如果主体是 tall 类型（如有尖耳朵的猫），建议使用 recommended_scale 或更小的值",
                "安全区域说明": f"安全区域是画布短边的 {args.safe_area*100:.0f}%，主体应该完全在此区域内以避免被文字遮挡"
            }
        }, indent=2, ensure_ascii=False))
        return
    
    # 解析参数
    scales = args.scales
    anchors = [parse_anchor(a) for a in args.anchors] if args.anchors else None
    rotations = args.rotations
    flips = [parse_flip(f) for f in args.flips] if args.flips else None
    opacities = args.opacities
    z_indices = getattr(args, 'z_indices', None)  # 使用 getattr 兼容旧版本 argparse
    
    # 如果使用模板配置，从 config.layout.subjects 补全 scale/anchor
    if merged_config:
        layout = merged_config.get("layout", {})
        subjects_cfg = layout.get("subjects", [])
        if subjects_cfg:
            if not scales:
                scales = [s.get("scale", 0.3) for s in subjects_cfg]
            if not anchors:
                anchors = [tuple(s.get("anchor", [0.5, 0.5])) for s in subjects_cfg]
    
    # 若模板要求 frame 在主体下方，先叠 frame 再叠主体
    base_canvas = None
    if merged_config and template_dir is not None:
        layers_cfg = merged_config.get("layers", {})
        frame_below = merged_config.get("_frame_below_subjects") or (isinstance(layers_cfg, dict) and layers_cfg.get("frame_below_subjects"))
        if frame_below:
            base_canvas = composer.background.copy()
            base_canvas = composer.apply_frame_and_decorations(base_canvas, merged_config, template_dir)

    # 执行合成（背景 + 主体，或 base_canvas(背景+frame) + 主体）
    result = composer.compose(
        scales=scales,
        anchors=anchors,
        rotations=rotations,
        flips=flips,
        opacities=opacities,
        z_indices=z_indices,
        use_template_config=args.use_template_config,
        base_canvas=base_canvas
    )
    
    # 按 config 叠加 frame 与 decorations（仅当 frame 未在主体下方时再叠一次）
    if merged_config and template_dir is not None:
        lc = merged_config.get("layers", {})
        fb = merged_config.get("_frame_below_subjects") or (isinstance(lc, dict) and lc.get("frame_below_subjects"))
        if not fb:
            result = composer.apply_frame_and_decorations(result, merged_config, template_dir)
    
    # 保存结果（NAMING_SPEC v2.0）
    seq = None
    if args.output_dir:
        # 使用命名规范：compose_{NNN}.png（不覆盖模式）
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        seq = PathHelper.get_next_seq(output_dir, "compose")
        output_filename = PathHelper.step_result_filename("compose", seq)
        output_path = output_dir / output_filename
    elif args.output:
        # 使用自定义输出路径
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        # 默认：使用当前目录
        output_path = Path("composed.png")
    
    result.save(output_path, "PNG")
    
    print(json.dumps({
        "status": "success",
        "output": str(output_path),
        "seq": seq,
        "size": result.size
    }, indent=2))


if __name__ == "__main__":
    main()
