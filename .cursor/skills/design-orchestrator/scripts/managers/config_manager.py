#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ConfigManager - 统一配置管理

职责：
1. 加载和缓存模板配置
2. 提供统一的配置访问接口
3. 处理变体选择和合并
4. 提供业务目标分析
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class ConfigManager:
    """统一的配置管理器"""
    
    def __init__(self, template_id: str, project_root: str):
        """
        初始化配置管理器
        
        Args:
            template_id: 模板ID（如 'fresh_blue_pink'）
            project_root: 项目根目录路径
        """
        self.template_id = template_id
        self.project_root = Path(project_root)
        self.template_dir = self.project_root / "templates" / template_id
        
        self._config: Optional[Dict] = None
        self._variant_config: Optional[Dict] = None
        self._merged_config: Optional[Dict] = None
    
    # ========== 配置加载 ==========
    
    def load(self) -> bool:
        """
        加载模板配置
        
        Returns:
            是否加载成功
        """
        config_path = self.template_dir / "config.json"
        if not config_path.exists():
            print(f"❌ 模板配置不存在: {config_path}")
            return False
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = json.load(f)
            return True
        except Exception as e:
            print(f"❌ 加载模板配置失败: {e}")
            return False
    
    def load_variant(self, variant_id: str = None, subject_count: int = 1) -> bool:
        """
        加载变体配置
        
        Args:
            variant_id: 变体ID，如果不提供则根据 subject_count 自动选择
            subject_count: 主体数量
            
        Returns:
            是否加载成功
        """
        if not self._config:
            self.load()
        
        # 自动选择变体
        if not variant_id:
            variant_id = self._auto_select_variant(subject_count)
        
        if not variant_id:
            return False
        
        variant_path = self.template_dir / "variants" / f"{variant_id}.json"
        if not variant_path.exists():
            print(f"⚠️ 变体配置不存在: {variant_path}")
            return False
        
        try:
            with open(variant_path, 'r', encoding='utf-8') as f:
                self._variant_config = json.load(f)
            self._merge_configs()
            return True
        except Exception as e:
            print(f"❌ 加载变体配置失败: {e}")
            return False
    
    def _auto_select_variant(self, subject_count: int) -> Optional[str]:
        """根据主体数量自动选择变体"""
        variants = self._config.get("variants", {}).get("available", [])
        for v in variants:
            if v.get("subject_count") == subject_count:
                return v.get("id")
        # 返回默认变体
        return self._config.get("variants", {}).get("default")
    
    def _merge_configs(self):
        """合并基础配置和变体配置"""
        if not self._config:
            return
        
        self._merged_config = self._config.copy()
        
        if self._variant_config:
            # 变体配置覆盖基础配置（深度合并 layout）
            if "layout" in self._variant_config:
                if "layout" not in self._merged_config:
                    self._merged_config["layout"] = {}
                self._merged_config["layout"].update(self._variant_config["layout"])
    
    # ========== 配置属性访问 ==========
    
    @property
    def config(self) -> Dict:
        """获取合并后的配置（优先）或基础配置"""
        if not self._config:
            self.load()
        return self._merged_config or self._config or {}
    
    @property
    def raw_config(self) -> Dict:
        """获取原始基础配置"""
        if not self._config:
            self.load()
        return self._config or {}
    
    @property
    def template_meta(self) -> Dict:
        """获取模板元信息"""
        return self.config.get("template_meta", {})
    
    @property
    def agent_summary(self) -> Dict:
        """获取 Agent 摘要信息"""
        return self.config.get("_agent_summary", {})
    
    @property
    def pipeline_steps(self) -> List[Dict]:
        """获取 pipeline 步骤定义"""
        return self.config.get("pipeline", {}).get("steps", [])
    
    @property
    def workflow(self) -> Dict:
        """获取工作流定义"""
        return self.agent_summary.get("workflow", {})
    
    @property
    def canvas(self) -> Dict:
        """获取画布配置"""
        return self.config.get("canvas", {})
    
    @property
    def canvas_size(self) -> tuple:
        """获取画布尺寸 (width, height)"""
        canvas = self.canvas
        return (canvas.get("width", 1024), canvas.get("height", 1024))
    
    @property
    def layers(self) -> Dict:
        """获取图层配置"""
        return self.config.get("layers", {})
    
    @property
    def text_config(self) -> Dict:
        """获取文字配置"""
        return self.config.get("text", {})
    
    @property
    def output_config(self) -> Dict:
        """获取输出配置"""
        return self.config.get("output", {})
    
    @property
    def output_naming_pattern(self) -> str:
        """获取输出文件命名模式"""
        return self.output_config.get("naming", {}).get("pattern", "{session_id}.png")
    
    @property
    def constraints(self) -> Dict:
        """获取约束配置"""
        return self.config.get("constraints", {})
    
    @property
    def validation(self) -> Dict:
        """获取验证配置"""
        return self.config.get("validation", {})
    
    # ========== Layout 相关 ==========
    
    @property
    def layout(self) -> Dict:
        """获取布局配置（来自变体或默认）"""
        return self.config.get("layout", {})
    
    def get_subject_layout(self, index: int = 0) -> Dict:
        """获取指定主体的布局配置"""
        subjects = self.layout.get("subjects", [])
        if index < len(subjects):
            return subjects[index]
        return {}
    
    def get_default_scale(self, index: int = 0) -> float:
        """获取默认 scale 值"""
        subject = self.get_subject_layout(index)
        return subject.get("scale", 0.62)
    
    def get_default_anchor(self, index: int = 0) -> List[float]:
        """获取默认 anchor 值"""
        subject = self.get_subject_layout(index)
        anchor = subject.get("anchor", {})
        return [anchor.get("x", 0.5), anchor.get("y", 0.5)]
    
    # ========== 业务目标分析 ==========
    
    def analyze_business_goal(self) -> Dict:
        """
        分析模板的业务目标
        
        Returns:
            业务目标分析结果（兼容旧代码的数据结构）
        """
        meta = self.template_meta
        summary = self.agent_summary
        
        target_product = meta.get('target_product', '')
        subject_type = meta.get('subject_type', '')
        subject_hint = meta.get('subject_hint', '')
        design_style = meta.get('design_style', '')
        extraction_target = summary.get('extraction_target', 'full')
        
        # 判断产品类型
        is_restoration = any(kw in target_product for kw in ['定制', '个性化', '地毯', '抱枕'])
        is_pet = subject_type == 'pet' or '宠物' in subject_hint
        is_person = subject_type == 'person' or '人' in subject_hint
        
        # 解析优化提示
        what_to_optimize = []
        if '圆' in subject_hint:
            what_to_optimize.append("边缘过渡自然柔和")
        if '边缘' in subject_hint or '毛躁' in subject_hint:
            what_to_optimize.append("抠图边缘干净无锯齿")
        if '残留' in subject_hint:
            what_to_optimize.append("无背景残留")
        
        if is_restoration and is_pet:
            business_understanding = {
                "core_value": "还原用户自己的宠物",
                "user_expectation": "用户想看到自己宠物的样子",
                "what_to_preserve": [
                    "宠物原始形状（包括耳朵、脸型）",
                    "毛色和花纹",
                    "表情特征",
                    "所有独特特征"
                ],
                "what_to_optimize": what_to_optimize,
                "what_NOT_to_do": [
                    "改变宠物形状",
                    "去掉或修改耳朵",
                    "过度美化",
                    "改变毛色"
                ],
                "allow_modification": False
            }
        elif is_restoration and is_person:
            business_understanding = {
                "core_value": "还原用户自己的照片",
                "user_expectation": "用户想看到自己的样子",
                "what_to_preserve": ["五官", "表情", "肤色"],
                "what_to_optimize": what_to_optimize,
                "what_NOT_to_do": ["改变五官", "过度美颜"],
                "allow_modification": False
            }
        else:
            business_understanding = {
                "core_value": "展示产品效果",
                "user_expectation": "用户想看到产品的设计效果",
                "what_to_preserve": ["整体风格", "设计元素"],
                "what_to_optimize": what_to_optimize,
                "what_NOT_to_do": [],
                "allow_modification": True
            }
        
        # 生成决策策略
        decisions = {
            "edge_strategy": "preserve_natural" if is_restoration else "can_stylize",
            "shape_strategy": "preserve_original" if is_restoration else "can_modify"
        }
        
        # 生成 prompt 策略
        prompt_strategy = {
            "primary_goal": f"提取{extraction_target}",
            "edge_treatment": "自然过渡" if is_restoration else "可以风格化",
            "preserve_features": True if is_restoration else False
        }
        
        # 返回统一的数据结构
        return {
            "raw_config": {
                "target_product": target_product,
                "subject_type": subject_type,
                "subject_hint": subject_hint,
                "design_style": design_style,
                "extraction_target": extraction_target
            },
            "business_understanding": business_understanding,
            "decisions": decisions,
            "prompt_strategy": prompt_strategy
        }
    
    # ========== 资源路径 ==========
    
    def get_background_path(self) -> Optional[str]:
        """获取背景图片路径"""
        bg = self.layers.get("background", {})
        if bg.get("enabled") and bg.get("path"):
            return str(self.template_dir / bg["path"])
        return None
    
    def get_frame_path(self) -> Optional[str]:
        """获取边框图片路径"""
        frame = self.layers.get("frame", {})
        if frame.get("enabled") and frame.get("path"):
            return str(self.template_dir / frame["path"])
        return None
    
    def get_reference_image_path(self) -> Optional[str]:
        """获取参考图路径"""
        refs_path = self.template_dir / "references" / "references.json"
        if not refs_path.exists():
            return None
        
        try:
            with open(refs_path, 'r', encoding='utf-8') as f:
                refs = json.load(f)
            
            ref_file = refs.get("reference_image")
            if ref_file:
                return str(self.template_dir / "references" / ref_file)
        except:
            pass
        
        return None
