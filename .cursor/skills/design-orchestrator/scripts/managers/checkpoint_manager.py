#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CheckpointManager - 统一检查点管理

职责：
1. 加载和解析检查点配置 (references.json)
2. 构建统一的检查点响应
3. 提供检查点验证逻辑
4. 视觉中心检查和旋转检查（v4.2 新增）
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 项目根目录（用于导入 lib）
PROJECT_ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(PROJECT_ROOT))


class CheckpointManager:
    """统一的检查点管理器"""
    
    # 支持的检查点名称
    CHECKPOINT_NAMES = ["after_extraction", "after_composition", "after_text"]
    
    def __init__(self, template_dir: str):
        """
        初始化检查点管理器
        
        Args:
            template_dir: 模板目录路径
        """
        self.template_dir = Path(template_dir)
        self.refs_path = self.template_dir / "references" / "references.json"
        self._refs: Optional[Dict] = None
    
    # ========== 配置加载 ==========
    
    def load(self) -> bool:
        """
        加载参考配置
        
        Returns:
            是否加载成功
        """
        if not self.refs_path.exists():
            print(f"⚠️ 参考配置不存在: {self.refs_path}")
            return False
        
        try:
            with open(self.refs_path, 'r', encoding='utf-8') as f:
                self._refs = json.load(f)
            return True
        except Exception as e:
            print(f"❌ 加载参考配置失败: {e}")
            return False
    
    @property
    def refs(self) -> Dict:
        """获取参考配置"""
        if self._refs is None:
            self.load()
        return self._refs or {}
    
    # ========== 检查点配置获取 ==========
    
    def get_config(self, checkpoint_name: str) -> Dict:
        """
        获取指定检查点的配置
        
        Args:
            checkpoint_name: 检查点名称 (after_extraction/after_composition/after_text)
            
        Returns:
            检查点配置字典
        """
        if checkpoint_name not in self.CHECKPOINT_NAMES:
            print(f"⚠️ 未知的检查点名称: {checkpoint_name}")
            return self._get_default_config(checkpoint_name)
        
        checkpoint_config = self.refs.get("checkpoint_config", {})
        config = checkpoint_config.get(checkpoint_name, {})
        
        if not config:
            return self._get_default_config(checkpoint_name)
        
        return config
    
    def _get_default_config(self, checkpoint_name: str) -> Dict:
        """获取默认检查点配置"""
        defaults = {
            "after_extraction": {
                "enabled": True,
                "description": "抠图完成后检查",
                "must_check": [
                    "边缘是否清晰自然",
                    "是否有背景残留",
                    "主体是否完整"
                ],
                "must_rollback_if": [
                    "有明显背景残留",
                    "主体被截断"
                ],
                "forbidden_conclusions": ["差不多", "还行", "基本符合"]
            },
            "after_composition": {
                "enabled": True,
                "description": "合成完成后检查",
                "must_check": [
                    "主体是否居中",
                    "主体是否被遮挡",
                    "整体比例是否协调"
                ],
                "must_rollback_if": [
                    "主体被文字/边框遮挡",
                    "主体超出安全区域"
                ],
                "forbidden_conclusions": ["差不多", "还行", "基本符合"]
            },
            "after_text": {
                "enabled": True,
                "description": "文字渲染后检查",
                "must_check": [
                    "文字是否清晰可读",
                    "文字是否遮挡主体",
                    "整体效果是否协调"
                ],
                "must_rollback_if": [
                    "文字遮挡主体关键部位",
                    "文字不可读"
                ],
                "forbidden_conclusions": ["差不多", "还行", "基本符合"]
            }
        }
        return defaults.get(checkpoint_name, {})
    
    # ========== 检查点响应构建 ==========
    
    def build_response(self, checkpoint_name: str, output_file: str,
                      additional_info: Dict = None) -> Dict:
        """
        构建统一的检查点响应
        
        Args:
            checkpoint_name: 检查点名称
            output_file: 输出文件路径
            additional_info: 额外信息
            
        Returns:
            检查点响应字典
        """
        config = self.get_config(checkpoint_name)
        
        response = {
            "name": checkpoint_name,
            "required": config.get("enabled", True),
            "description": config.get("description", ""),
            
            # Agent 必须检查的项目
            "must_check": config.get("must_check", []),
            
            # 触发回退的条件
            "must_rollback_if": config.get("must_rollback_if", []),
            
            # 禁止使用的敷衍结论
            "forbidden_conclusions": config.get("forbidden_conclusions", []),
            
            # 要求的输出格式
            "required_output_format": config.get("required_output_format"),
            
            # 需要检查的文件
            "output_to_check": output_file,
            
            # 参考图（如果有）
            "reference_image": self._get_reference_image(checkpoint_name)
        }
        
        # 定量检查（合成后）
        if checkpoint_name == "after_composition":
            quantitative = self._get_quantitative_check()
            if quantitative:
                response["quantitative_check"] = quantitative
        
        # 合并额外信息
        if additional_info:
            response.update(additional_info)
        
        return response
    
    def _get_reference_image(self, checkpoint_name: str = None) -> Optional[str]:
        """获取参考图路径"""
        ref_file = self.refs.get("reference_image")
        if ref_file:
            ref_path = self.template_dir / "references" / ref_file
            if ref_path.exists():
                return str(ref_path)
        return None
    
    def _get_quantitative_check(self) -> Optional[Dict]:
        """获取定量检查配置（用于合成后检查）"""
        placement_guide = self.refs.get("placement_guide", {})
        items = placement_guide.get("items", [])
        
        if not items:
            return None
        
        for item in items:
            subject_info = item.get("subject_info", {})
            if subject_info:
                return {
                    "target_center": subject_info.get("center_percent", {}),
                    "target_area_ratio": subject_info.get("area_ratio", {}).get("value"),
                    "tolerance": {
                        "position": "±5%",
                        "area_ratio": "±3%"
                    }
                }
        
        return None
    
    # ========== 检查点验证 ==========
    
    def validate_checkpoint(self, checkpoint_name: str, check_results: Dict) -> Dict:
        """
        验证检查点结果
        
        Args:
            checkpoint_name: 检查点名称
            check_results: Agent 提供的检查结果
            
        Returns:
            验证结果
        """
        config = self.get_config(checkpoint_name)
        
        # 检查是否使用了禁止的结论
        forbidden = config.get("forbidden_conclusions", [])
        conclusion = check_results.get("conclusion", "")
        
        used_forbidden = False
        for f in forbidden:
            if f in conclusion:
                used_forbidden = True
                break
        
        # 检查是否触发回退条件
        must_rollback_if = config.get("must_rollback_if", [])
        issues = check_results.get("issues", [])
        
        should_rollback = False
        rollback_reasons = []
        for condition in must_rollback_if:
            for issue in issues:
                if condition.lower() in issue.lower():
                    should_rollback = True
                    rollback_reasons.append(condition)
        
        return {
            "passed": not should_rollback and not used_forbidden,
            "used_forbidden_conclusion": used_forbidden,
            "should_rollback": should_rollback,
            "rollback_reasons": rollback_reasons,
            "warnings": []
        }
    
    # ========== 业务目标相关检查 ==========
    
    def get_business_quality_checklist(self, business_analysis: Dict) -> Dict:
        """
        基于业务分析生成质量检查清单
        
        Args:
            business_analysis: 业务分析结果（来自 ConfigManager）
            
        Returns:
            质量检查清单
        """
        understanding = business_analysis.get("understanding", {})
        core_value = understanding.get("core_value", "")
        what_to_preserve = understanding.get("what_to_preserve", [])
        is_pet = understanding.get("is_pet", False)
        
        checklist = {
            "business_goal": core_value,
            "check_items": [],
            "NOT_quality_issues": []
        }
        
        if is_pet:
            checklist["check_items"] = [
                "特征完整性: 耳朵、眼睛、鼻子、毛色都保留了吗？",
                "边缘质量: 边缘是否干净自然？",
                "背景残留: 是否有背景残留？",
                "像原图吗: 用户能认出是自己的宠物吗？"
            ]
            checklist["NOT_quality_issues"] = [
                "❌ '耳朵太尖' 不是问题 - 这是宠物原本的样子",
                "❌ '形状不够圆' 不是问题 - 宠物本来就不是圆的",
                "❌ '毛发太乱' 不是问题 - 这是宠物的特征"
            ]
        else:
            checklist["check_items"] = [
                "主体完整性: 主体是否完整无截断？",
                "边缘质量: 边缘是否清晰？",
                "整体效果: 是否符合设计要求？"
            ]
        
        return checklist
    
    # ========== 视觉中心和旋转检查（v4.2 新增）==========
    
    def detect_head_tilt(self, image_path: str, api_token: str = None) -> Dict[str, Any]:
        """
        检测主体头部倾斜角度和视觉中心
        
        Args:
            image_path: 图片路径
            api_token: Replicate API token（可选）
            
        Returns:
            {
                "is_tilted": bool,
                "tilt_angle": float,
                "visual_center": {"x": int, "y": int},
                "recommended_rotation": float,
                "confidence": str
            }
        """
        try:
            from lib.api.image_understanding import IsaacClient
            client = IsaacClient(api_token=api_token)
            return client.detect_head_tilt(image_path)
        except Exception as e:
            print(f"⚠️ 头部倾斜检测失败: {e}")
            return {
                "is_tilted": False,
                "tilt_angle": 0.0,
                "visual_center": {"x": 50, "y": 50},
                "recommended_rotation": 0.0,
                "confidence": "failed",
                "error": str(e)
            }
    
    def build_final_checkpoint(
        self,
        output_file: str,
        template_config: Dict = None,
        include_tilt_check: bool = True,
        api_token: str = None
    ) -> Dict:
        """
        构建最终检查点（包含视觉中心和旋转检查）
        
        Args:
            output_file: 最终输出文件路径
            template_config: 模板配置（检查是否定义了旋转）
            include_tilt_check: 是否包含倾斜检测
            api_token: Replicate API token
            
        Returns:
            完整的最终检查点配置
        """
        # 基础检查点
        base_checkpoint = self.build_response("after_text", output_file)
        
        # 添加视觉中心检查和旋转检查
        base_checkpoint["must_check"] = base_checkpoint.get("must_check", []) + [
            "视觉中心是否合理（主体头部应接近画面中心）",
            "主体是否端正（如果歪斜且模板未定义旋转，需要调整）"
        ]
        
        base_checkpoint["must_rollback_if"] = base_checkpoint.get("must_rollback_if", []) + [
            "主体明显歪斜（倾斜角度>10°）且模板未定义旋转"
        ]
        
        # 检查模板是否定义了旋转
        template_rotation = None
        if template_config:
            # 从 variant 或 layout 中获取旋转配置
            layout = template_config.get("layout", {})
            subjects = layout.get("subjects", [])
            if subjects:
                template_rotation = subjects[0].get("rotation", None)
            
            # 也检查 reference_subjects_info
            ref_info = template_config.get("reference_subjects_info", [])
            if ref_info and not template_rotation:
                template_rotation = ref_info[0].get("rotation", None)
        
        base_checkpoint["template_rotation"] = template_rotation
        base_checkpoint["has_template_rotation"] = template_rotation is not None and template_rotation != 0
        
        # 如果需要进行倾斜检测
        if include_tilt_check:
            tilt_info = self.detect_head_tilt(output_file, api_token=api_token)
            base_checkpoint["tilt_detection"] = tilt_info
            
            # 判断是否需要旋转校正
            if tilt_info.get("is_tilted", False) and abs(tilt_info.get("tilt_angle", 0)) > 5:
                if not base_checkpoint["has_template_rotation"]:
                    base_checkpoint["rotation_correction_needed"] = True
                    base_checkpoint["suggested_rotation"] = tilt_info.get("recommended_rotation", 0)
                else:
                    base_checkpoint["rotation_correction_needed"] = False
                    base_checkpoint["rotation_note"] = f"模板已定义旋转角度 {template_rotation}°，跳过自动校正"
            else:
                base_checkpoint["rotation_correction_needed"] = False
        
        # 添加视觉中心检查
        base_checkpoint["visual_center_check"] = {
            "enabled": True,
            "expected_range": {"x": [40, 60], "y": [40, 60]},  # 期望视觉中心在中央区域
            "tolerance": 15  # 容差百分比
        }
        
        return base_checkpoint
    
    def evaluate_rotation_need(
        self,
        tilt_info: Dict,
        template_config: Dict = None,
        threshold: float = 8.0
    ) -> Dict:
        """
        评估是否需要旋转校正
        
        Args:
            tilt_info: 倾斜检测结果
            template_config: 模板配置
            threshold: 触发旋转校正的角度阈值（默认 8°）
            
        Returns:
            {
                "needs_rotation": bool,
                "rotation_angle": float,
                "reason": str
            }
        """
        result = {
            "needs_rotation": False,
            "rotation_angle": 0.0,
            "reason": ""
        }
        
        # 检查模板是否已定义旋转
        template_rotation = None
        if template_config:
            layout = template_config.get("layout", {})
            subjects = layout.get("subjects", [])
            if subjects:
                template_rotation = subjects[0].get("rotation", None)
        
        if template_rotation is not None and template_rotation != 0:
            result["reason"] = f"模板已定义旋转 {template_rotation}°，使用模板设置"
            result["rotation_angle"] = template_rotation
            return result
        
        # 检查是否需要校正
        tilt_angle = abs(tilt_info.get("tilt_angle", 0))
        confidence = tilt_info.get("confidence", "low")
        
        if tilt_angle > threshold and confidence in ["high", "medium"]:
            result["needs_rotation"] = True
            result["rotation_angle"] = tilt_info.get("recommended_rotation", 0)
            result["reason"] = f"检测到头部倾斜 {tilt_info.get('tilt_angle', 0):.1f}°，建议旋转校正"
        elif tilt_angle > threshold and confidence == "low":
            result["reason"] = f"检测到可能倾斜 {tilt_angle:.1f}°，但置信度低，建议人工确认"
        else:
            result["reason"] = f"头部端正（倾斜角度 {tilt_angle:.1f}° < 阈值 {threshold}°）"
        
        return result
