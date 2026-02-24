#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flux 2 Pro 图片编辑 API

官方文档: https://replicate.com/black-forest-labs/flux-2-pro
模型 ID: black-forest-labs/flux-2-pro

特点:
- 高质量图像编辑
- 优秀的风格转换能力
- 不支持中文文字渲染

费用: $0.05/次

输入参数 (官方 API):
- prompt: 编辑描述 (必填)
- input_images: 输入图片数组 (必填，数组格式)
- aspect_ratio: 宽高比 (可选)
- output_format: 输出格式 (可选，默认 "webp")
- output_quality: 输出质量 (可选，默认 80)
- safety_tolerance: 安全等级 (可选，1-6)

输出: 编辑后的图片
"""

import logging
from pathlib import Path
from typing import Union, Optional

from lib.api.base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


class Flux2Pro(BaseClient):
    """
    Flux 2 Pro 图片编辑客户端
    
    使用示例:
        editor = Flux2Pro()
        result = editor.edit(
            image_path="input.png",
            output_path="output.png",
            prompt="convert to oil painting style",
        )
        
        if result.success:
            print(f"输出: {result.output_path}")
    """
    
    # 模型配置
    MODEL_ID = "black-forest-labs/flux-2-pro"
    COST_PER_RUN = 0.05  # USD
    
    # 模型信息（供 Agent 参考）
    INFO = {
        "name": "Flux 2 Pro",
        "description": "高质量图像编辑，优秀的风格转换能力",
        "cost_usd": 0.05,
        "speed": "5-15s",
        "chinese_text": False,
        "max_resolution": "1MP",
        "best_for": ["style_transfer", "high_quality_edit", "artistic"],
        "doc_url": "https://replicate.com/black-forest-labs/flux-2-pro",
    }
    
    def edit(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        prompt: str,
        aspect_ratio: str = "1:1",
        output_format: str = "png",
        output_quality: int = 90,
        safety_tolerance: int = 5,
    ) -> ApiResult:
        """
        编辑图片
        
        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径
            prompt: 编辑描述
            aspect_ratio: 宽高比 (默认 "1:1")
            output_format: 输出格式 (默认 "png")
            output_quality: 输出质量 1-100 (默认 90)
            safety_tolerance: 安全等级 1-6 (默认 5)
            
        Returns:
            ApiResult 对象
        """
        image_path = Path(image_path)
        output_path = Path(output_path)
        
        if not image_path.exists():
            return ApiResult(
                success=False,
                error=f"Input image not found: {image_path}",
                model="Flux 2 Pro",
            )
        
        logger.info(f"Flux 2 Pro: Editing {image_path.name}")
        logger.debug(f"Prompt: {prompt}")
        
        # 转换为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 构建输入参数（贴合官方 API 文档）
        # 注意: Flux 2 Pro 使用 input_images 参数，数组格式
        input_data = {
            "prompt": prompt,
            "input_images": [image_uri],  # 数组格式
            "aspect_ratio": aspect_ratio,
            "output_format": output_format,
            "output_quality": output_quality,
            "safety_tolerance": safety_tolerance,
        }
        
        # 调用 API
        result = self._make_api_call(
            model_id=self.MODEL_ID,
            input_data=input_data,
            output_path=output_path,
            cost_usd=self.COST_PER_RUN,
            model_name="Flux 2 Pro",
        )
        
        if result.success:
            logger.info(f"Flux 2 Pro: Done in {result.duration_ms}ms, cost ${result.cost_usd}")
        else:
            logger.error(f"Flux 2 Pro: Failed - {result.error}")
        
        return result


# 便捷函数
def edit_image(
    image_path: Union[str, Path],
    output_path: Union[str, Path],
    prompt: str,
    api_token: Optional[str] = None,
    **kwargs,
) -> ApiResult:
    """
    便捷函数：编辑图片
    
    Args:
        image_path: 输入图像路径
        output_path: 输出图像路径
        prompt: 编辑描述
        api_token: API Token (可选)
        **kwargs: 其他参数
        
    Returns:
        ApiResult 对象
    """
    client = Flux2Pro(api_token=api_token)
    return client.edit(image_path, output_path, prompt, **kwargs)
