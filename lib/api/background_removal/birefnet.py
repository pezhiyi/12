#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
BiRefNet 背景移除 API

官方文档: https://replicate.com/men1scus/birefnet
模型 ID: men1scus/birefnet:f74986db...

特点:
- 专业级边缘处理
- 优秀的毛发/透明物体分割
- 基于 A100 GPU 运行

费用: 约 $0.0014/次

输入参数 (官方 API):
- image: 图片 URI (必填)

输出: 透明 PNG 图像
"""

import logging
from pathlib import Path
from typing import Union, Optional

from lib.api.base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


class BiRefNet(BaseClient):
    """
    BiRefNet 背景移除客户端
    
    使用示例:
        remover = BiRefNet()
        result = remover.remove("input.jpg", "output.png")
        
        if result.success:
            print(f"输出: {result.output_path}")
            print(f"耗时: {result.duration_ms}ms")
    """
    
    # 模型配置
    MODEL_ID = "men1scus/birefnet:f74986db0355b58403ed20963af156525e2891ea3c2d499bfbfb2a28cd87c5d7"
    COST_PER_RUN = 0.0014  # USD
    
    # 模型信息（供 Agent 参考）
    INFO = {
        "name": "BiRefNet",
        "description": "专业级背景移除，适合毛发、透明物体、复杂边缘",
        "cost_usd": 0.0014,
        "speed": "1-7s",
        "quality": "professional",
        "best_for": ["pet", "hair", "transparent", "complex_edge"],
        "gpu": "Nvidia A100 (80GB)",
        "doc_url": "https://replicate.com/men1scus/birefnet",
    }
    
    def remove(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
    ) -> ApiResult:
        """
        移除图像背景
        
        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径 (透明 PNG)
            
        Returns:
            ApiResult 对象，包含:
            - success: 是否成功
            - output_path: 输出文件路径
            - duration_ms: 耗时 (ms)
            - cost_usd: 费用
            - error: 错误信息 (如果失败)
        """
        image_path = Path(image_path)
        output_path = Path(output_path)
        
        if not image_path.exists():
            return ApiResult(
                success=False,
                error=f"Input image not found: {image_path}",
                model="BiRefNet",
            )
        
        logger.info(f"BiRefNet: Removing background from {image_path.name}")
        
        # 转换为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 构建输入参数（贴合官方 API 文档）
        input_data = {
            "image": image_uri,
        }
        
        # 调用 API
        result = self._make_api_call(
            model_id=self.MODEL_ID,
            input_data=input_data,
            output_path=output_path,
            cost_usd=self.COST_PER_RUN,
            model_name="BiRefNet",
        )
        
        if result.success:
            logger.info(f"BiRefNet: Done in {result.duration_ms}ms, cost ${result.cost_usd}")
        else:
            logger.error(f"BiRefNet: Failed - {result.error}")
        
        return result


# 便捷函数
def remove_background(
    image_path: Union[str, Path],
    output_path: Union[str, Path],
    api_token: Optional[str] = None,
) -> ApiResult:
    """
    便捷函数：移除图像背景
    
    Args:
        image_path: 输入图像路径
        output_path: 输出图像路径
        api_token: API Token (可选)
        
    Returns:
        ApiResult 对象
    """
    client = BiRefNet(api_token=api_token)
    return client.remove(image_path, output_path)
