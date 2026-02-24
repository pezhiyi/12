# -*- coding: utf-8 -*-
"""
Base64 编码工具 - 解决 Windows PowerShell 中文传递问题

使用方法:
    # Python 中解码
    from lib.utils.encoding import decode_base64_text
    text = decode_base64_text(args.text_b64)  # 返回解码后的中文
    
    # PowerShell 中编码
    $text = "小花花"
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
    $base64 = [Convert]::ToBase64String($bytes)
    python script.py --text-b64 $base64
"""

import base64
from typing import Optional


def decode_base64_text(b64_text: Optional[str]) -> Optional[str]:
    """
    解码 Base64 编码的 UTF-8 文本
    
    Args:
        b64_text: Base64 编码的字符串，或 None
        
    Returns:
        解码后的 UTF-8 字符串，或 None（如果输入为 None）
        
    Raises:
        ValueError: 如果 Base64 解码失败
    """
    if b64_text is None:
        return None
    
    try:
        decoded_bytes = base64.b64decode(b64_text)
        return decoded_bytes.decode('utf-8')
    except Exception as e:
        raise ValueError(f"Base64 decode failed: {e}")


def encode_text_to_base64(text: str) -> str:
    """
    将文本编码为 Base64（用于测试或生成命令）
    
    Args:
        text: 要编码的文本
        
    Returns:
        Base64 编码的字符串
    """
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def get_text_with_b64_fallback(
    plain_text: Optional[str],
    b64_text: Optional[str],
    param_name: str = "text"
) -> Optional[str]:
    """
    获取文本，优先使用 Base64 编码版本
    
    优先级: b64_text > plain_text
    
    Args:
        plain_text: 普通文本参数（可能有编码问题）
        b64_text: Base64 编码的文本参数
        param_name: 参数名（用于日志）
        
    Returns:
        解码后的文本，或 None
    """
    # Base64 版本优先级最高
    if b64_text:
        try:
            decoded = decode_base64_text(b64_text)
            return decoded
        except ValueError as e:
            # Base64 解码失败，回退到普通文本
            import logging
            logging.getLogger(__name__).warning(
                f"Failed to decode {param_name}-b64, falling back to plain {param_name}: {e}"
            )
    
    # 回退到普通文本
    return plain_text
