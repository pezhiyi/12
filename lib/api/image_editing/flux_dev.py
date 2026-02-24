#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flux Dev 图片编辑 API

官方文档: https://replicate.com/black-forest-labs/flux-dev
模型 ID: black-forest-labs/flux-dev

特点:
- 通用编辑能力
- 费用低
- 适合基础编辑需求

费用: $0.025/次

输入参数 (官方 API):
- prompt: 编辑描述 (必填)
- image: 输入图片 (必填，字符串 URI 格式)
- prompt_strength: 编辑强度 (可选，0-1，默认 0.8)
- num_outputs: 输出数量 (可选，默认 1)
- output_format: 输出格式 (可选，默认 "webp")
- output_quality: 输出质量 (可选，默认 80)

输出: 编辑后的图片
"""

import logging
from pathlib import Path
from typing import Union, Optional

from lib.api.base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


class FluxDev(BaseClient):
    """
    Flux Dev 图片编辑客户端
    
    使用示例:
        editor = FluxDev()
        result = editor.edit(
            image_path="input.png",
            output_path="output.png",
            prompt="add sunglasses",
            prompt_strength=0.7,
        )
        
        if result.success:
            print(f"输出: {result.output_path}")
    """
    
    # 模型配置
    MODEL_ID = "black-forest-labs/flux-dev"
    COST_PER_RUN = 0.025  # USD
    
    # 模型信息（供 Agent 参考）
    INFO = {
        "name": "Flux Dev",
        "description": "通用编辑能力，费用低，适合基础编辑需求",
        "cost_usd": 0.025,
        "speed": "8s",
        "chinese_text": False,
        "max_resolution": "1MP",
        "best_for": ["general_edit", "budget_priority", "basic"],
        "doc_url": "https://replicate.com/black-forest-labs/flux-dev",
    }
    
    def edit(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        prompt: str,
        prompt_strength: float = 0.8,
        output_format: str = "png",
        output_quality: int = 90,
    ) -> ApiResult:
        """
        编辑图片
        
        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径
            prompt: 编辑描述
            prompt_strength: 编辑强度 0-1 (默认 0.8)
            output_format: 输出格式 (默认 "png")
            output_quality: 输出质量 1-100 (默认 90)
            
        Returns:
            ApiResult 对象
        """
        image_path = Path(image_path)
        output_path = Path(output_path)
        
        if not image_path.exists():
            return ApiResult(
                success=False,
                error=f"Input image not found: {image_path}",
                model="Flux Dev",
            )
        
        logger.info(f"Flux Dev: Editing {image_path.name}")
        logger.debug(f"Prompt: {prompt}, Strength: {prompt_strength}")
        
        # 转换为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 构建输入参数（贴合官方 API 文档）
        # 注意: Flux Dev 使用 image 参数，字符串格式（非数组）
        input_data = {
            "prompt": prompt,
            "image": image_uri,  # 字符串格式
            "prompt_strength": prompt_strength,
            "output_format": output_format,
            "output_quality": output_quality,
            "num_outputs": 1,
        }
        
        # 调用 API
        result = self._make_api_call(
            model_id=self.MODEL_ID,
            input_data=input_data,
            output_path=output_path,
            cost_usd=self.COST_PER_RUN,
            model_name="Flux Dev",
        )
        
        if result.success:
            logger.info(f"Flux Dev: Done in {result.duration_ms}ms, cost ${result.cost_usd}")
        else:
            logger.error(f"Flux Dev: Failed - {result.error}")
        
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
    client = FluxDev(api_token=api_token)
    return client.edit(image_path, output_path, prompt, **kwargs)
