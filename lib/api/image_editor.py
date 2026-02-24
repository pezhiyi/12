#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图像编辑客户端

图生图编辑专用 API 客户端，支持：
- Flux 2 Pro: 精确编辑、文字渲染、JSON 控制、角色一致性
- Nano Banana Pro: 4K 输出、14 图融合、专业调色
- Nano Banana: 快速编辑、低成本、对话式编辑

官方文档：
- Flux 2 Pro: https://replicate.com/black-forest-labs/flux-2-pro
- Nano Banana Pro: https://replicate.com/google/nano-banana-pro
- Nano Banana: https://replicate.com/google/nano-banana
"""

import logging
import time
import urllib.request
from pathlib import Path
from typing import Union, Optional, Dict, Any, List
from datetime import datetime

from .base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


# 模型能力配置
MODEL_INFO = {
    "flux-2-pro": {
        "id": "black-forest-labs/flux-2-pro",
        "cost_usd": 0.045,
        "quality": "professional",
        "speed": "8-15s",
        "text_rendering": "excellent",
        "max_resolution": "4MP",
        "max_images": 8,
        "best_for": ["文字渲染", "角色一致性", "JSON 控制", "精确编辑"],
        "image_param": "input_images",  # 官方 API: input_images (数组格式)
        "image_as_array": True,  # 必须是数组
        "supports_negative_prompt": False,  # 不支持负向提示
    },
    "nano-banana-pro": {
        "id": "google/nano-banana-pro",
        "cost_usd": 0.08,
        "quality": "professional",
        "speed": "10-15s",
        "text_rendering": "excellent",
        "max_resolution": "4K",
        "max_images": 14,
        "best_for": ["4K 输出", "多图融合", "专业调色", "5 人一致性"],
        "image_param": "image_input",  # 数组格式
        "image_as_array": True,
    },
    "nano-banana": {
        "id": "google/nano-banana",
        "cost_usd": 0.02,
        "quality": "standard",
        "speed": "5-10s",
        "text_rendering": "good",
        "max_resolution": "1K",
        "max_images": 3,
        "best_for": ["快速编辑", "对话式编辑", "低成本", "角色一致性"],
        "image_param": "image_input",  # 数组格式
        "image_as_array": True,
    },
    "flux-dev": {
        "id": "black-forest-labs/flux-dev",
        "cost_usd": 0.025,
        "quality": "standard",
        "speed": "10-20s",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 1,
        "best_for": ["开发测试"],
        "image_param": "image",  # 官方 API: image (字符串格式 URI)
        "image_as_array": False,
    },
}


class ImageEditor(BaseClient):
    """
    图像编辑客户端
    
    专注于图生图编辑任务，提供简洁的接口和智能模型选择。
    
    使用示例:
        editor = ImageEditor()
        result = editor.edit("input.jpg", "Make the background blue", "output.png")
        if result.success:
            print(f"Saved to: {result.output_path}")
    """
    
    def edit(
        self,
        image_path: Union[str, Path],
        prompt: str,
        output_path: Union[str, Path],
        model: str = "flux-2-pro",
        aspect_ratio: str = None,
        seed: int = None,
        guidance: float = None,
        steps: int = None,
        extra_params: Dict[str, Any] = None,
    ) -> ApiResult:
        """
        编辑图像
        
        Args:
            image_path: 输入图像路径
            prompt: 编辑指令（自然语言）
            output_path: 输出路径
            model: 模型名称，默认 "flux-2-pro"
            aspect_ratio: 宽高比（如 "1:1", "16:9"）
            seed: 随机种子（用于复现）
            guidance: 引导强度
            steps: 推理步数
            extra_params: 额外参数（直接传递给 API）
            
        Returns:
            ApiResult 对象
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
        model_info = MODEL_INFO.get(model, MODEL_INFO["flux-2-pro"])
        model_id = model_info["id"]
        cost_usd = model_info["cost_usd"]
        
        logger.info(f"Editing image: {image_path} -> {output_path} (model: {model})")
        logger.info(f"Prompt: {prompt[:100]}...")
        
        # 转换图像为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 根据模型构建输入参数
        input_data = self._build_input(
            model_info=model_info,
            image_uri=image_uri,
            prompt=prompt,
            aspect_ratio=aspect_ratio,
            seed=seed,
            guidance=guidance,
            steps=steps,
            extra_params=extra_params,
        )
        
        # 调用 API（使用自定义方法处理不同的输出格式）
        return self._make_edit_call(
            model_id=model_id,
            input_data=input_data,
            output_path=output_path,
            cost_usd=cost_usd,
            model_name=model,
        )
    
    def _build_input(
        self,
        model_info: Dict,
        image_uri: str,
        prompt: str,
        aspect_ratio: str = None,
        seed: int = None,
        guidance: float = None,
        steps: int = None,
        extra_params: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        根据模型构建 API 输入参数
        
        不同模型有不同的参数格式（来自官方 API 文档）：
        - Flux 2 Pro: input_images（数组格式）
        - Flux Dev: image（字符串 URI）
        - Nano Banana: image_input（数组格式）
        - Nano Banana Pro: image_input（数组格式）
        """
        input_data = {"prompt": prompt}
        
        # 处理图像参数（根据模型配置）
        image_param = model_info.get("image_param", "image")
        if model_info.get("image_as_array", False):
            # Flux 2 Pro 和 Nano Banana 系列需要数组格式
            input_data[image_param] = [image_uri]
            logger.debug(f"Using array format for {image_param}: [image_uri]")
        else:
            # Flux Dev 使用字符串格式
            input_data[image_param] = image_uri
            logger.debug(f"Using string format for {image_param}: image_uri")
        
        # 添加可选参数
        if aspect_ratio:
            input_data["aspect_ratio"] = aspect_ratio
        if seed is not None:
            input_data["seed"] = seed
        if guidance is not None:
            # Flux 2 Pro 使用 guidance，其他模型可能用不同名称
            input_data["guidance"] = guidance
        if steps is not None:
            input_data["steps"] = steps
        
        # 添加额外参数
        if extra_params:
            input_data.update(extra_params)
        
        return input_data
    
    def _make_edit_call(
        self,
        model_id: str,
        input_data: Dict,
        output_path: Path,
        cost_usd: float,
        model_name: str,
    ) -> ApiResult:
        """
        执行编辑 API 调用
        
        处理不同模型的输出格式差异。
        """
        start_time = time.time()
        
        try:
            output = self._run_with_retry(model_id, input_data)
            duration_ms = int((time.time() - start_time) * 1000)
            
            # 获取输出 URL
            output_url = self._get_output_url(output)
            if not output_url:
                return ApiResult(
                    success=False,
                    error="No output URL from model",
                    duration_ms=duration_ms,
                    model=model_name,
                    cost_usd=cost_usd,
                )
            
            # 下载到本地
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            if self._download_url(output_url, output_path):
                return ApiResult(
                    success=True,
                    output_path=output_path,
                    duration_ms=duration_ms,
                    model=model_name,
                    cost_usd=cost_usd,
                    metadata={"url": output_url},
                )
            else:
                return ApiResult(
                    success=False,
                    error=f"Failed to download output to {output_path}",
                    duration_ms=duration_ms,
                    model=model_name,
                    cost_usd=cost_usd,
                    metadata={"url": output_url},
                )
            
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            return ApiResult(
                success=False,
                error=str(e),
                duration_ms=duration_ms,
                model=model_name,
                cost_usd=cost_usd,
            )
    
    @staticmethod
    def choose_model(
        needs_text: bool = False,
        needs_4k: bool = False,
        num_images: int = 1,
        needs_consistency: bool = False,
        needs_pro_editing: bool = False,
        budget_usd: float = None,
    ) -> Dict[str, Any]:
        """
        智能选择编辑模型
        
        Args:
            needs_text: 是否需要文字渲染
            needs_4k: 是否需要 4K 输出
            num_images: 参考图数量
            needs_consistency: 是否需要角色/产品一致性
            needs_pro_editing: 是否需要专业编辑（光照、景深）
            budget_usd: 预算限制（USD）
            
        Returns:
            {"model": str, "reason": str, "cost": float}
        """
        # 必须用 Nano Banana Pro 的场景
        if needs_4k:
            return {
                "model": "nano-banana-pro",
                "reason": "4K 输出仅此支持",
                "cost": 0.08,
            }
        if num_images > 8:
            return {
                "model": "nano-banana-pro",
                "reason": f"需要融合 {num_images} 张图（最多 14）",
                "cost": 0.08,
            }
        if needs_pro_editing:
            return {
                "model": "nano-banana-pro",
                "reason": "专业编辑（光照/景深/色彩）",
                "cost": 0.08,
            }
        
        # Flux 2 Pro 性价比场景
        if needs_consistency and num_images <= 8:
            return {
                "model": "flux-2-pro",
                "reason": "角色一致性 + 性价比",
                "cost": 0.045,
            }
        if needs_text and (not budget_usd or budget_usd >= 0.045):
            return {
                "model": "flux-2-pro",
                "reason": "文字渲染最佳",
                "cost": 0.045,
            }
        
        # 预算敏感场景
        if budget_usd and budget_usd < 0.03:
            return {
                "model": "nano-banana",
                "reason": "预算限制",
                "cost": 0.02,
            }
        
        # 默认
        return {
            "model": "flux-2-pro",
            "reason": "综合性价比",
            "cost": 0.045,
        }
    
    def edit_smart(
        self,
        image_path: Union[str, Path],
        prompt: str,
        output_path: Union[str, Path],
        needs_text: bool = False,
        needs_4k: bool = False,
        num_images: int = 1,
        needs_consistency: bool = False,
        needs_pro_editing: bool = False,
        budget_usd: float = None,
        **kwargs,
    ) -> ApiResult:
        """
        智能编辑（自动选择最佳模型）
        
        Args:
            image_path: 输入图像路径
            prompt: 编辑指令
            output_path: 输出路径
            needs_text: 是否需要文字渲染
            needs_4k: 是否需要 4K 输出
            num_images: 参考图数量
            needs_consistency: 是否需要角色/产品一致性
            needs_pro_editing: 是否需要专业编辑
            budget_usd: 预算限制
            **kwargs: 其他参数（传递给 edit 方法）
            
        Returns:
            ApiResult 对象
        """
        choice = self.choose_model(
            needs_text=needs_text,
            needs_4k=needs_4k,
            num_images=num_images,
            needs_consistency=needs_consistency,
            needs_pro_editing=needs_pro_editing,
            budget_usd=budget_usd,
        )
        logger.info(f"Smart model selection: {choice['model']} ({choice['reason']})")
        return self.edit(image_path, prompt, output_path, model=choice["model"], **kwargs)
