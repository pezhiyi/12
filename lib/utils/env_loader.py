#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
环境变量加载

从环境变量或 .env 文件加载配置，用于 API Token 等敏感信息。
优先级：传入参数 > 环境变量 REPLICATE_API_TOKEN > .env 文件
"""

import os
from pathlib import Path
from typing import Optional


def _find_env_file() -> Optional[Path]:
    """从当前目录向上查找 .env 文件"""
    cwd = Path.cwd()
    for _ in range(10):
        env_file = cwd / ".env"
        if env_file.exists():
            return env_file
        parent = cwd.parent
        if parent == cwd:
            break
        cwd = parent
    return None


def _parse_env_token(env_path: Path) -> Optional[str]:
    """从 .env 文件解析 REPLICATE_API_TOKEN"""
    try:
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and line.startswith("REPLICATE_API_TOKEN="):
                token = line.split("=", 1)[1].strip().strip("'\"").strip()
                if token:
                    return token
                break
    except Exception:
        pass
    return None


def get_replicate_token(project_root: Optional[Path] = None) -> Optional[str]:
    """
    获取 Replicate API Token

    优先级：环境变量 REPLICATE_API_TOKEN > .env 文件

    Args:
        project_root: 项目根目录（含 .env 的目录），None 时从 cwd 向上查找

    Returns:
        API Token 字符串，未找到时返回 None
    """
    # 1. 环境变量
    token = os.environ.get("REPLICATE_API_TOKEN", "").strip()
    if token:
        return token

    # 2. .env 文件
    if project_root:
        env_file = project_root / ".env"
    else:
        env_file = _find_env_file()
    if env_file and env_file.exists():
        return _parse_env_token(env_file)

    return None
