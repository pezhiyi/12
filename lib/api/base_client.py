#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
API 客户端基类

提供所有 API 客户端共享的功能：
- API Token 管理
- 图像转 Data URI
- 下载远程图像
- 重试逻辑（处理 429 速率限制）
- 统一返回格式 ApiResult
"""

import os
import base64
import time
import urllib.request
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Union

from lib.utils.env_loader import get_replicate_token

logger = logging.getLogger(__name__)

try:
    import replicate
    from replicate.exceptions import ReplicateError
    HAS_REPLICATE = True
except ImportError:
    HAS_REPLICATE = False
    ReplicateError = Exception  # Fallback


@dataclass
class ApiResult:
    """
    统一的 API 返回结果
    
    所有 API 客户端方法都返回此类型，简化调用方处理逻辑。
    
    Attributes:
        success: 是否成功
        output_path: 输出文件路径（如果已保存到磁盘）
        output_bytes: 原始二进制数据（可选，用于不保存到磁盘的场景）
        error: 错误信息（如果失败）
        duration_ms: API 调用耗时（毫秒）
        cost_usd: 估算费用（USD）
        model: 使用的模型名称
        metadata: 额外信息（如 API 返回的 URL、参数等）
    """
    success: bool
    output_path: Optional[Path] = None
    output_bytes: Optional[bytes] = None
    error: Optional[str] = None
    duration_ms: int = 0
    cost_usd: float = 0.0
    model: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __bool__(self) -> bool:
        """允许直接用 if result: 判断成功"""
        return self.success


class BaseClient:
    """
    API 客户端基类
    
    提供：
    - API Token 管理
    - 图像处理工具方法
    - 带重试的 API 调用
    - 统一错误处理
    """
    
    def __init__(self, api_token: Optional[str] = None):
        """
        初始化客户端

        Args:
            api_token: API token，优先级：传入参数 > 环境变量 > .env 文件
        """
        self.api_token = api_token or get_replicate_token()
        if not self.api_token:
            raise ValueError(
                "REPLICATE_API_TOKEN not set. "
                "Add it to .env or set REPLICATE_API_TOKEN environment variable. "
                "See .env.example for reference."
            )

        if not HAS_REPLICATE:
            raise ImportError("replicate package not installed. Run: pip install replicate")
        
        # 设置环境变量供 replicate 库使用
        os.environ["REPLICATE_API_TOKEN"] = self.api_token
    
    # ============================================================
    # 图像处理工具方法
    # ============================================================
    
    def _image_to_data_uri(self, image_path: Union[str, Path]) -> str:
        """
        将本地图像转换为 Data URI
        
        Args:
            image_path: 图像文件路径
            
        Returns:
            Data URI 字符串 (data:image/png;base64,...)
        """
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
            
        data = base64.b64encode(path.read_bytes()).decode("utf-8")
        
        suffix = path.suffix.lower()
        mime_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        mime_type = mime_types.get(suffix, "image/png")
        
        return f"data:{mime_type};base64,{data}"
    
    def _download_url(self, url: str, output_path: Path) -> bool:
        """
        下载 URL 到本地文件
        
        Args:
            url: 远程 URL
            output_path: 保存路径
            
        Returns:
            是否成功
        """
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(url, output_path)
            return output_path.exists() and output_path.stat().st_size > 0
        except Exception as e:
            logger.error(f"Download failed: {url} -> {output_path}: {e}")
            return False
    
    def _download_bytes(self, output) -> Optional[bytes]:
        """
        从 API 输出获取二进制数据
        
        处理多种输出格式：URL 字符串、FileOutput 对象、bytes 等
        
        Args:
            output: API 返回的输出
            
        Returns:
            图像二进制数据
        """
        if output is None:
            return None
            
        # 直接是 bytes
        if isinstance(output, bytes):
            return output
        
        # 有 read 方法的对象
        if hasattr(output, 'read'):
            return output.read()
        
        # URL 字符串
        if isinstance(output, str) and output.startswith(('http://', 'https://')):
            with urllib.request.urlopen(output) as response:
                return response.read()
        
        # FileOutput 对象（有 url 属性）
        if hasattr(output, 'url'):
            with urllib.request.urlopen(output.url) as response:
                return response.read()
        
        # 列表（取第一个）
        if isinstance(output, list) and len(output) > 0:
            return self._download_bytes(output[0])
        
        # 迭代器
        try:
            for item in output:
                return self._download_bytes(item)
        except TypeError:
            pass
        
        logger.warning(f"Unknown output type: {type(output)}")
        return None
    
    def _get_output_url(self, output) -> Optional[str]:
        """
        从 API 输出提取 URL
        
        Args:
            output: API 返回的输出
            
        Returns:
            URL 字符串
        """
        if output is None:
            return None
        
        if isinstance(output, str):
            return output
        
        if hasattr(output, 'url'):
            return output.url
        
        if isinstance(output, list) and len(output) > 0:
            return self._get_output_url(output[0])
        
        try:
            for item in output:
                return self._get_output_url(item)
        except TypeError:
            pass
        
        return str(output)
    
    # ============================================================
    # API 调用方法
    # ============================================================
    
    def _run_with_retry(
        self, 
        model_id: str, 
        input_data: dict, 
        max_retries: int = 3,
        initial_wait: float = 5.0
    ) -> Any:
        """
        带重试的 API 调用，自动处理 429 速率限制
        
        Args:
            model_id: Replicate 模型 ID
            input_data: 输入参数
            max_retries: 最大重试次数
            initial_wait: 初始等待时间（秒）
            
        Returns:
            API 输出
            
        Raises:
            RuntimeError: 重试用尽后仍然失败
        """
        last_error = None
        
        for attempt in range(max_retries):
            try:
                logger.debug(f"API call attempt {attempt + 1}/{max_retries}: {model_id}")
                return replicate.run(model_id, input=input_data)
                
            except ReplicateError as e:
                last_error = e
                error_str = str(e).lower()
                
                # 可重试的错误类型
                retryable_errors = [
                    "429", "rate limit",           # 速率限制
                    "timeout", "timed out",        # 超时
                    "connection", "ssl",           # 网络连接问题
                    "502", "503", "504",           # 服务器临时错误
                ]
                
                is_retryable = any(err in error_str for err in retryable_errors)
                
                if is_retryable and attempt < max_retries - 1:
                    # 指数退避：5s, 10s, 20s
                    wait_time = initial_wait * (2 ** attempt)
                    logger.warning(f"Retryable error, waiting {wait_time}s before retry... ({e})")
                    time.sleep(wait_time)
                    continue
                
                # 非可重试错误或重试次数用尽
                raise RuntimeError(f"API call failed: {e}")
                
            except Exception as e:
                last_error = e
                error_str = str(e).lower()
                
                # 网络超时等临时错误也应该重试
                retryable_errors = ["timeout", "timed out", "connection", "ssl"]
                is_retryable = any(err in error_str for err in retryable_errors)
                
                if is_retryable and attempt < max_retries - 1:
                    wait_time = initial_wait * (2 ** attempt)
                    logger.warning(f"Retryable error, waiting {wait_time}s before retry... ({e})")
                    time.sleep(wait_time)
                    continue
                
                raise RuntimeError(f"API call failed: {e}")
        
        raise RuntimeError(f"API call failed after {max_retries} retries: {last_error}")
    
    def _make_api_call(
        self,
        model_id: str,
        input_data: dict,
        output_path: Optional[Path] = None,
        cost_usd: float = 0.0,
        model_name: str = ""
    ) -> ApiResult:
        """
        统一的 API 调用包装器
        
        Args:
            model_id: Replicate 模型 ID
            input_data: 输入参数
            output_path: 输出文件路径（可选）
            cost_usd: 估算费用
            model_name: 模型名称（用于日志）
            
        Returns:
            ApiResult 对象
        """
        start_time = time.time()
        
        try:
            output = self._run_with_retry(model_id, input_data)
            duration_ms = int((time.time() - start_time) * 1000)
            
            # 获取二进制数据
            image_bytes = self._download_bytes(output)
            if not image_bytes:
                return ApiResult(
                    success=False,
                    error="No output from model",
                    duration_ms=duration_ms,
                    model=model_name,
                    cost_usd=cost_usd,
                )
            
            # 保存到文件（如果指定了路径）
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(image_bytes)
                
                if not output_path.exists():
                    return ApiResult(
                        success=False,
                        error=f"Failed to save output to {output_path}",
                        duration_ms=duration_ms,
                        model=model_name,
                        cost_usd=cost_usd,
                    )
            
            return ApiResult(
                success=True,
                output_path=output_path,
                output_bytes=image_bytes if not output_path else None,
                duration_ms=duration_ms,
                model=model_name,
                cost_usd=cost_usd,
                metadata={
                    "url": self._get_output_url(output),
                }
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
