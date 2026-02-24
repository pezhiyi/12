#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Isaac 0.1 视觉语言模型客户端

用于图像理解：前置分析（位置、头部、主体）、最终检测（质量验收）。
官方文档：https://replicate.com/perceptron-ai-inc/isaac-0.1
"""

import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ..base_client import BaseClient

logger = logging.getLogger(__name__)

MODEL_ID = "perceptron-ai-inc/isaac-0.1"
COST_USD = 0.01
DEFAULT_MAX_NEW_TOKENS = 256

# 前置分析：一次获取位置、面积、类型等（组合 prompt）
FULL_ANALYSIS_PROMPT = """Analyze this image for design editing. Reply in one block with:
1. head_location: where is the head/face (x%, y% center, approximate size %)
2. subject_center: main subject center (x%, y%)
3. subject_area_ratio: subject area as % of image
4. subject_type: pet/person/product, brief description
5. placement_hint: suggested placement for composition (e.g. center, upper-third)
6. quality_notes: any issues (blur, cut-off, lighting) for retouch
Format as JSON or key=value for parsing."""

# 头部倾斜检测 prompt
HEAD_TILT_PROMPT = """Analyze the head/face tilt in this image.
1. Is the head tilted? (yes/no)
2. If tilted, estimate the tilt_angle in degrees: positive = clockwise, negative = counter-clockwise. Range: -45 to +45.
3. visual_center: where is the visual center of the subject (x%, y%)? This is where the eye is naturally drawn.
4. eyes_line_angle: the angle of the line connecting both eyes (0 = horizontal, positive = right eye higher)
5. recommended_rotation: what rotation angle would make the head upright? (opposite of tilt_angle)

Reply as JSON: {"is_tilted": bool, "tilt_angle": float, "visual_center": {"x": int, "y": int}, "eyes_line_angle": float, "recommended_rotation": float, "confidence": "high/medium/low"}"""


class IsaacClient(BaseClient):
    """
    Isaac 0.1 视觉理解客户端

    用于：
    - 前置分析：头部/主体位置、面积、类型，供抠头/放置/美化使用
    - 最终检测：结合模板与用户需求，验收结果（pass/items/suggestions）
    """

    def __init__(self, api_token: Optional[str] = None):
        super().__init__(api_token=api_token)

    def _run_isaac(
        self,
        image_uri: str,
        prompt: str,
        response: str = "text",
        max_new_tokens: int = DEFAULT_MAX_NEW_TOKENS,
    ) -> str:
        """
        调用 Isaac 0.1 API，返回文本结果。

        Args:
            image_uri: 图片 data URI 或 URL
            prompt: 问题或指令
            response: "text" 或 "box"（需要空间/坐标时用 box）
            max_new_tokens: 最大生成长度

        Returns:
            模型输出的文本字符串
        """
        import replicate

        input_data = {
            "image": image_uri,
            "prompt": prompt,
            "max_new_tokens": max_new_tokens,
        }
        if response:
            input_data["response"] = response

        output = self._run_with_retry(MODEL_ID, input_data)

        # Isaac 返回文本：可能是 str、list（streaming）、或带 .output 的对象
        if isinstance(output, str):
            return output.strip()
        if isinstance(output, list):
            return "".join(str(x) for x in output).strip()
        if hasattr(output, "output"):
            return str(getattr(output, "output", output)).strip()
        return str(output).strip()

    def analyze(
        self,
        image_path: Union[str, Path],
        question: str,
        response: str = "text",
        max_new_tokens: int = DEFAULT_MAX_NEW_TOKENS,
    ) -> str:
        """
        通用图像分析（一问一答）。

        Args:
            image_path: 本地图片路径
            question: 问题
            response: "text" 或 "box"（需要坐标时用 box）
            max_new_tokens: 最大 token 数

        Returns:
            模型回答的文本
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
        image_uri = self._image_to_data_uri(image_path)
        return self._run_isaac(
            image_uri, question, response=response, max_new_tokens=max_new_tokens
        )

    def get_subject_info(
        self,
        image_path: Union[str, Path],
        use_box: bool = False,
    ) -> Dict[str, Any]:
        """
        前置分析：一次获取主体完整信息（位置、大小、类型等）。

        Args:
            image_path: 图片路径
            use_box: 是否请求 response=box（空间信息更精确）

        Returns:
            解析后的 dict，可能包含 head_location, subject_center, area_ratio, subject_type, description 等
        """
        raw = self.analyze(
            image_path,
            FULL_ANALYSIS_PROMPT,
            response="box" if use_box else "text",
        )
        return self._parse_subject_info(raw)

    def _parse_subject_info(self, raw: str) -> Dict[str, Any]:
        """从 Isaac 文本输出解析为结构化 dict。"""
        result = {"raw": raw}
        # 尝试 JSON
        try:
            # 常见：```json ... ``` 或直接 {...}
            m = re.search(r"\{[\s\S]*?\}", raw)
            if m:
                result.update(json.loads(m.group()))
                return result
        except json.JSONDecodeError:
            pass
        # 简单 key=value
        for part in raw.replace("\n", " ").split(","):
            if ":" in part or "=" in part:
                sep = ":" if ":" in part else "="
                k, _, v = part.strip().partition(sep)
                k = k.strip().lower().replace(" ", "_")
                v = v.strip()
                if k and v:
                    result[k] = v
        return result

    def final_check(
        self,
        image_path: Union[str, Path],
        checklist: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        最终检测：检查结果图是否达标。

        Args:
            image_path: 最终图路径
            checklist: 检测项列表，默认通用清单

        Returns:
            {"pass": bool, "items": [{"name", "pass", "detail"}], "suggestions": str, "raw": str}
        """
        checklist = checklist or [
            "主体完整（无裁切、无遮挡）",
            "抠图干净（无背景残留、边缘自然）",
            "位置合理",
            "无残影或明显瑕疵",
        ]
        prompt = (
            "Check this image. For each item answer pass/fail and brief reason. "
            f"Items: {checklist}. "
            "Format as JSON: pass (overall boolean), items (list of name, pass, detail), suggestions (string)."
        )
        raw = self.analyze(image_path, prompt)
        return self._parse_final_check(raw, checklist)

    def _parse_final_check(self, raw: str, checklist: List[str]) -> Dict[str, Any]:
        """解析最终检测结果为 pass/items/suggestions。"""
        result = {"pass": False, "items": [], "suggestions": "", "raw": raw}
        try:
            m = re.search(r"\{[\s\S]*?\}", raw)
            if m:
                data = json.loads(m.group())
                result["pass"] = data.get("pass", False)
                result["items"] = data.get("items", [])
                result["suggestions"] = data.get("suggestions", "") or ""
                return result
        except json.JSONDecodeError:
            pass
        # 启发式：包含 "pass" 且为 true/yes
        if re.search(r"\b(?:pass|yes|true|通过)\b", raw, re.I):
            result["pass"] = True
        return result

    def detect_head_tilt(
        self,
        image_path: Union[str, Path],
    ) -> Dict[str, Any]:
        """
        检测头部倾斜角度和视觉中心。

        Args:
            image_path: 图片路径

        Returns:
            {
                "is_tilted": bool,           # 是否倾斜
                "tilt_angle": float,         # 倾斜角度（度），正=顺时针
                "visual_center": {"x": int, "y": int},  # 视觉中心（百分比）
                "eyes_line_angle": float,    # 眼睛连线角度
                "recommended_rotation": float,  # 建议的旋转校正角度
                "confidence": str,           # 置信度 high/medium/low
                "raw": str                   # 原始响应
            }
        """
        raw = self.analyze(image_path, HEAD_TILT_PROMPT, response="text")
        return self._parse_head_tilt(raw)

    def _parse_head_tilt(self, raw: str) -> Dict[str, Any]:
        """解析头部倾斜检测结果。"""
        result = {
            "is_tilted": False,
            "tilt_angle": 0.0,
            "visual_center": {"x": 50, "y": 50},
            "eyes_line_angle": 0.0,
            "recommended_rotation": 0.0,
            "confidence": "low",
            "raw": raw
        }
        
        # 预处理：如果 raw 中包含 'text': 字段，提取其内容
        text_content = raw
        text_match = re.search(r"'text':\s*'([^']*)'", raw)
        if text_match:
            text_content = text_match.group(1)
        
        try:
            # 尝试解析 JSON - 查找所有可能的 JSON 对象
            # 优先查找包含 is_tilted 的 JSON
            json_matches = re.findall(r'\{[^{}]*\}', text_content)
            data = None
            
            for json_str in json_matches:
                try:
                    parsed = json.loads(json_str)
                    if "is_tilted" in parsed or "tilt_angle" in parsed:
                        data = parsed
                        break
                except json.JSONDecodeError:
                    continue
            
            if data:
                result["is_tilted"] = bool(data.get("is_tilted", False))
                result["tilt_angle"] = float(data.get("tilt_angle", 0.0))
                
                # 解析视觉中心（可能是像素值或百分比）
                vc = data.get("visual_center", {})
                if isinstance(vc, dict):
                    x_val = vc.get("x", 50)
                    y_val = vc.get("y", 50)
                    # 如果值大于 100，假设是像素值，转换为百分比（假设画布 1000x1000）
                    if x_val > 100:
                        x_val = int(x_val / 10)  # 简化转换
                    if y_val > 100:
                        y_val = int(y_val / 10)
                    result["visual_center"] = {"x": int(x_val), "y": int(y_val)}
                
                result["eyes_line_angle"] = float(data.get("eyes_line_angle", 0.0))
                
                # 处理拼写错误：recommended_rotational rotation
                rec_rot = data.get("recommended_rotation") or data.get("recommended_rotational rotation", 0.0)
                result["recommended_rotation"] = float(rec_rot)
                result["confidence"] = data.get("confidence", "medium")
                
                # 如果 tilt_angle 有值但 recommended_rotation 为 0，自动计算
                if result["tilt_angle"] != 0 and result["recommended_rotation"] == 0:
                    result["recommended_rotation"] = -result["tilt_angle"]
                
                return result
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            logger.debug(f"JSON parsing failed: {e}")
        
        # 启发式解析
        # 检查是否倾斜
        if re.search(r'"is_tilted"\s*:\s*true', text_content, re.I):
            result["is_tilted"] = True
        elif re.search(r"\b(?:yes|tilted|倾斜)\b", text_content, re.I):
            result["is_tilted"] = True
        
        # 尝试提取角度数值
        angle_match = re.search(r'"tilt_angle"\s*:\s*(-?\d+\.?\d*)', text_content)
        if angle_match:
            result["tilt_angle"] = float(angle_match.group(1))
            result["recommended_rotation"] = -result["tilt_angle"]
            result["is_tilted"] = abs(result["tilt_angle"]) > 5
        
        # 提取置信度
        conf_match = re.search(r'"confidence"\s*:\s*"(\w+)"', text_content)
        if conf_match:
            result["confidence"] = conf_match.group(1)
        
        return result


def run_analysis(
    image_path: Union[str, Path],
    question: str,
    response: str = "text",
    api_token: Optional[str] = None,
) -> str:
    """便捷函数：单次分析。"""
    client = IsaacClient(api_token=api_token)
    return client.analyze(image_path, question, response=response)
