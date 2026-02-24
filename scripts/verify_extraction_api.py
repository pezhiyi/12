#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证抠图 API 是否可用

运行此脚本检查 BiRefNet/Replicate API 是否正确配置。
若失败会打印具体原因和解决步骤。
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

def main():
    print("=" * 60)
    print("  抠图 API 验证")
    print("=" * 60)
    
    # 1. 检查 replicate 包
    try:
        import replicate
        print("  ✓ replicate 包已安装")
    except ImportError:
        print("  ✗ replicate 包未安装")
        print("    解决: pip install replicate")
        return 1
    
    # 2. 检查 token
    from lib.utils.env_loader import get_replicate_token
    token = get_replicate_token(PROJECT_ROOT)
    if not token:
        print("  ✗ REPLICATE_API_TOKEN 未设置")
        print("    复制 .env.example 为 .env 并填入: REPLICATE_API_TOKEN=r8_你的token")
        return 1
    print(f"  ✓ REPLICATE_API_TOKEN 已配置")
    
    # 3. 检查 ReplicateClient
    try:
        from lib.api.replicate_client import ReplicateClient
        client = ReplicateClient()
        print("  ✓ ReplicateClient 初始化成功")
    except Exception as e:
        print(f"  ✗ ReplicateClient 初始化失败: {e}")
        return 1
    
    print()
    print("  抠图 API 已就绪。")
    return 0

if __name__ == "__main__":
    sys.exit(main())
