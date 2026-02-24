#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
851-labs Background Remover API

官方文档: https://replicate.com/851-labs/background-remover
模型 ID: 851-labs/background-remover:a029dff3...

特点:
- 费用极低（约 BiRefNet 的 1/3）
- 速度快（约 3 秒）
- 15M+ 运行次数，稳定可靠
- 基于 transparent-background 库

费用: $0.00047/次（约 2127 次/$1）

输入参数 (官方 API):
- image: 图片 URI (必填)
- format: 输出格式 (可选，默认 "png")
- reverse: 反转前景/背景 (可选，默认 False)
- threshold: 阈值 (可选，默认 0)
- background_type: 背景类型 (可选，默认 "rgba")

输出: 透明 PNG 图像

适用场景:
- 简单背景移除
- 批量处理（预算优先）
- 边缘要求不高的场景

不适用场景:
- 复杂毛发边缘（建议用 BiRefNet）
- 透明/半透明物体（建议用 BiRefNet）
"""

import logging
from pathlib import Path
from typing import Union, Optional

from lib.api.base_client import BaseClient, ApiResult

logger = logging.getLogger(__name__)


class BackgroundRemover851(BaseClient):
    """
    851-labs Background Remover 客户端
    
    使用示例:
        remover = BackgroundRemover851()
        result = remover.remove("input.jpg", "output.png")
        
        if result.success:
            print(f"输出: {result.output_path}")
            print(f"耗时: {result.duration_ms}ms")
    """
    
    # 模型配置（官方 API 文档）
    MODEL_ID = "851-labs/background-remover:a029dff38972b5fda4ec5d75d7d1cd25aeff621d2cf4946a41055d7db66b80bc"
    COST_PER_RUN = 0.00047  # USD
    
    # 模型信息（供 Agent 参考）
    INFO = {
        "name": "851-labs Background Remover",
        "description": "费用极低，速度快，适合简单场景和批量处理",
        "cost_usd": 0.00047,
        "speed": "~3s",
        "quality": "standard",
        "best_for": ["simple_background", "batch_processing", "budget_priority"],
        "not_for": ["hair_detail", "transparent_object", "complex_edge"],
        "gpu": "Nvidia T4",
        "doc_url": "https://replicate.com/851-labs/background-remover",
    }
    
    def remove(
        self,
        image_path: Union[str, Path],
        output_path: Union[str, Path],
        format: str = "png",
        reverse: bool = False,
        threshold: int = 0,
        background_type: str = "rgba",
    ) -> ApiResult:
        """
        移除图像背景
        
        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径 (透明 PNG)
            format: 输出格式 (默认 "png")
            reverse: 反转前景/背景 (默认 False)
            threshold: 阈值 (默认 0)
            background_type: 背景类型 (默认 "rgba")
            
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
                model="851-labs Background Remover",
            )
        
        logger.info(f"851-labs: Removing background from {image_path.name}")
        
        # 转换为 Data URI
        image_uri = self._image_to_data_uri(image_path)
        
        # 构建输入参数（贴合官方 API 文档）
        input_data = {
            "image": image_uri,
            "format": format,
            "reverse": reverse,
            "threshold": threshold,
            "background_type": background_type,
        }
        
        # 调用 API
        result = self._make_api_call(
            model_id=self.MODEL_ID,
            input_data=input_data,
            output_path=output_path,
            cost_usd=self.COST_PER_RUN,
            model_name="851-labs Background Remover",
        )
        
        if result.success:
            logger.info(f"851-labs: Done in {result.duration_ms}ms, cost ${result.cost_usd}")
        else:
            logger.error(f"851-labs: Failed - {result.error}")
        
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
    client = BackgroundRemover851(api_token=api_token)
    return client.remove(image_path, output_path)
