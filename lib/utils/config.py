#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
配置管理模块

加载和保存配置文件
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional


def load_config(path: Path) -> Dict[str, Any]:
    """
    加载 JSON 配置文件
    
    Args:
        path: 配置文件路径
        
    Returns:
        配置字典
    """
    if not path.exists():
        return {}
        
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in {path}: {e}")


def save_config(path: Path, config: Dict[str, Any]):
    """
    保存配置到 JSON 文件
    
    Args:
        path: 配置文件路径
        config: 配置字典
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(config, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def get_env(key: str, default: str = None) -> Optional[str]:
    """
    获取环境变量
    
    Args:
        key: 环境变量名
        default: 默认值
        
    Returns:
        环境变量值
    """
    return os.environ.get(key, default)


def load_env_file(path: Path = None):
    """
    加载 .env 文件
    
    Args:
        path: .env 文件路径，默认为项目根目录
    """
    if path is None:
        # 查找项目根目录
        current = Path.cwd()
        while current != current.parent:
            env_file = current / ".env"
            if env_file.exists():
                path = env_file
                break
            current = current.parent
            
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                os.environ[key] = value


class Config:
    """配置管理类"""
    
    def __init__(self, config_path: Path = None):
        """
        初始化配置
        
        Args:
            config_path: 配置文件路径
        """
        self._config = {}
        self._config_path = config_path
        
        if config_path and config_path.exists():
            self._config = load_config(config_path)
            
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        支持点号分隔的嵌套键，如 "layouts.double.subject_a"
        
        Args:
            key: 配置键
            default: 默认值
            
        Returns:
            配置值
        """
        keys = key.split(".")
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
                
        return value
        
    def set(self, key: str, value: Any):
        """
        设置配置值
        
        Args:
            key: 配置键
            value: 配置值
        """
        keys = key.split(".")
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
            
        config[keys[-1]] = value
        
    def save(self):
        """保存配置到文件"""
        if self._config_path:
            save_config(self._config_path, self._config)
            
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self._config.copy()
