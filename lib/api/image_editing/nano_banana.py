#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Nano Banana 图片编辑 API

官方文档: https://replicate.com/google/nano-banana
模型 ID: google/nano-banana

特点:
- 性价比最高
- 支持中文文字渲染
- 最大 2K 分辨率

费用: $0.025/次

输入参数 (官方 API):
- prompt: 编辑描述 (必填)
- image_input: 输入图片数组 (必填，数组格式)
- resolution: 分辨率 (可选，"1K"/"2K"，默认 "1K")

输出: 编辑后的图片
"""

import logging
from pathlib import Path
from typing import Union, Optional, Literal

from lib.api.base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


class NanoBanana(BaseClient):
    """
    Nano Banana 图片编辑客户端
    
    使用示例:
        editor = NanoBanana()
        result = editor.edit(
            image_path="input.png",
            output_path="output.png",
            prompt="添加中文文字'可爱的猫咪'",
        )
        
        if result.success:
            print(f"输出: {result.output_path}")
    """
    
    # 模型配置
    MODEL_ID = "google/nano-banana"
    COST_PER_RUN = 0.025  # USD
    
    # 模型信息（供 Agent 参考）
    INFO = {
        "name": "Nano Banana",
        "description": "性价比最高，支持中文文字渲染",
        "cost_usd": 0.025,
        "speed": "4-8s",
        "chinese_text": True,
        "max_resolution": "2K",
        "best_for": ["chinese_text", "budget_priority", "general_edit"],
        "doc_url": "https://replicate.com/google/nano-banana",
    }
    
    def edit(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        prompt: str,
        resolution: Literal["1K", "2K"] = "1K",
    ) -> ApiResult:
        """
        编辑图片
        
        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径
            prompt: 编辑描述（支持中文）
            resolution: 分辨率 ("1K" 或 "2K"，默认 "1K")
            
        Returns:
            ApiResult 对象
        """
        image_path = Path(image_path)
        output_path = Path(output_path)
        
        if not image_path.exists():
            return ApiResult(
                success=False,
                error=f"Input image not found: {image_path}",
                model="Nano Banana",
            )
        
        logger.info(f"Nano Banana: Editing {image_path.name}")
        logger.debug(f"Prompt: {prompt}, Resolution: {resolution}")
        
        # 转换为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 构建输入参数（贴合官方 API 文档）
        # 注意: Nano Banana 使用 image_input 参数，数组格式
        input_data = {
            "prompt": prompt,
            "image_input": [image_uri],  # 数组格式
            "resolution": resolution,
        }
        
        # 调用 API
        result = self._make_api_call(
            model_id=self.MODEL_ID,
            input_data=input_data,
            output_path=output_path,
            cost_usd=self.COST_PER_RUN,
            model_name="Nano Banana",
        )
        
        if result.success:
            logger.info(f"Nano Banana: Done in {result.duration_ms}ms, cost ${result.cost_usd}")
        else:
            logger.error(f"Nano Banana: Failed - {result.error}")
        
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
    client = NanoBanana(api_token=api_token)
    return client.edit(image_path, output_path, prompt, **kwargs)
