#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
背景移除客户端

抠图专用 API 客户端，支持：
- BiRefNet: 高精度抠图，适合毛发、透明物体、复杂边缘
- Background Remover: 快速抠图（已弃用，仅保留兼容）

官方文档：
- BiRefNet: https://replicate.com/men1scus/birefnet
- Background Remover: https://replicate.com/851-labs/background-remover
"""

import logging
from pathlib import Path
from typing import Union, Optional

from .base_client import BaseClient, ApiResult
from .models_config import get_model_id, get_model_cost

logger = logging.getLogger(__name__)


# 模型能力配置
MODEL_INFO = {
    "birefnet": {
        "id": "men1scus/birefnet:f74986db0355b58403ed20963af156525e2891ea3c2d499bfbfb2a28cd87c5d7",
        "cost_usd": 0.0014,
        "quality": "professional",
        "speed": "1-7s",
        "best_for": ["毛发", "透明物体", "复杂边缘", "高分辨率"],
        "params": ["image"],  # 仅需 image 参数
    },
    "background-remover": {
        "id": "851-labs/background-remover",
        "cost_usd": 0.00053,
        "quality": "standard",
        "speed": "3s",
        "best_for": ["简单场景", "快速预览"],
        "params": ["image"],
        "deprecated": True,  # 已弃用
    },
}


class BackgroundRemover(BaseClient):
    """
    背景移除客户端
    
    专注于抠图任务，提供简洁的接口和智能模型选择。
    
    使用示例:
        remover = BackgroundRemover()
        result = remover.remove("input.jpg", "output.png")
        if result.success:
            print(f"Saved to: {result.output_path}")
    """
    
    def remove(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        model: str = "birefnet"
    ) -> ApiResult:
        """
        移除图像背景
        
        Args:
            image_path: 输入图像路径
            output_path: 输出路径（透明 PNG）
            model: 模型名称，默认 "birefnet"
            
        Returns:
            ApiResult 对象，包含：
            - success: 是否成功
            - output_path: 输出文件路径
            - error: 错误信息（如果失败）
            - duration_ms: 耗时
            - cost_usd: 费用
        """
        image_path = Path(image_path)
        output_path = Path(output_path)
        
        # 验证输入
        if not image_path.exists():
            return ApiResult(
                success=False,
                error=f"Input image not found: {image_path}",
                model=model,
            )
        
        # 获取模型信息
        model_info = MODEL_INFO.get(model, MODEL_INFO["birefnet"])
        model_id = model_info["id"]
        cost_usd = model_info["cost_usd"]
        
        # 警告弃用模型
        if model_info.get("deprecated"):
            logger.warning(f"Model '{model}' is deprecated, consider using 'birefnet'")
        
        logger.info(f"Removing background: {image_path} -> {output_path} (model: {model})")
        
        # 转换图像为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # BiRefNet 只需要 image 参数
        input_data = {"image": image_uri}
        
        # 调用 API
        return self._make_api_call(
            model_id=model_id,
            input_data=input_data,
            output_path=output_path,
            cost_usd=cost_usd,
            model_name=model,
        )
    
    @staticmethod
    def choose_model(
        subject_type: str = "general",
        quality: str = "high"
    ) -> dict:
        """
        智能选择抠图模型
        
        Args:
            subject_type: 主体类型
                - "pet": 宠物（毛发复杂）
                - "hair": 人物/毛发
                - "transparent": 透明物体
                - "simple": 简单形状
                - "general": 通用
            quality: 质量需求
                - "high": 高质量（默认）
                - "standard": 标准
                - "preview": 快速预览
                
        Returns:
            {"model": str, "reason": str, "cost": float}
        """
        # 快速预览场景（已弃用，现在都用 birefnet）
        if quality == "preview":
            return {
                "model": "birefnet",
                "reason": "快速预览（background-remover 已弃用）",
                "cost": 0.0014,
            }
        
        # 复杂主体必须用 BiRefNet
        if subject_type in ("pet", "hair", "transparent"):
            return {
                "model": "birefnet",
                "reason": f"{subject_type} 类型需要高精度边缘处理",
                "cost": 0.0014,
            }
        
        # 默认使用 BiRefNet（质量优先）
        return {
            "model": "birefnet",
            "reason": "默认高质量抠图",
            "cost": 0.0014,
        }
    
    def remove_smart(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        subject_type: str = "general",
        quality: str = "high"
    ) -> ApiResult:
        """
        智能抠图（自动选择最佳模型）
        
        Args:
            image_path: 输入图像路径
            output_path: 输出路径
            subject_type: 主体类型（pet/hair/transparent/simple/general）
            quality: 质量需求（high/standard/preview）
            
        Returns:
            ApiResult 对象
        """
        choice = self.choose_model(subject_type, quality)
        logger.info(f"Smart model selection: {choice['model']} ({choice['reason']})")
        return self.remove(image_path, output_path, model=choice["model"])
