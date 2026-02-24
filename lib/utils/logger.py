#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
日志模块

提供统一的日志功能
"""

import logging
import sys
from pathlib import Path
from typing import Optional


# 全局日志格式
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logger(
    name: str = None,
    level: int = logging.INFO,
    log_file: Path = None,
    format_string: str = None
) -> logging.Logger:
    """
    设置日志记录器
    
    Args:
        name: 日志名称
        level: 日志级别
        log_file: 日志文件路径
        format_string: 日志格式
        
    Returns:
        Logger 对象
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 避免重复添加 handler
    if logger.handlers:
        return logger
        
    formatter = logging.Formatter(
        format_string or LOG_FORMAT,
        datefmt=DATE_FORMAT
    )
    
    # 控制台输出
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 文件输出
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(
            log_file,
            encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
    return logger


def get_logger(name: str = None) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志名称，通常使用 __name__
        
    Returns:
        Logger 对象
    """
    logger = logging.getLogger(name)
    
    # 如果没有配置过，进行基本配置
    if not logger.handlers and not logging.root.handlers:
        setup_logger(name)
        
    return logger


class SessionLogger:
    """会话日志记录器"""
    
    def __init__(self, session_dir: Path):
        """
        初始化会话日志
        
        Args:
            session_dir: 会话目录
        """
        self.session_dir = session_dir
        self.logs_dir = session_dir / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        
        # 设置不同的日志文件
        self.execution_log = self.logs_dir / "execution.log"
        self.execution_jsonl = self.logs_dir / "execution.jsonl"
        self.api_calls_jsonl = self.logs_dir / "api_calls.jsonl"
        self.errors_log = self.logs_dir / "errors.log"
        
        # 创建 logger
        self.logger = setup_logger(
            f"session_{session_dir.name}",
            log_file=self.execution_log
        )
        
    def log(self, level: str, step: str, message: str, **kwargs):
        """
        记录日志
        
        Args:
            level: 日志级别 (INFO/WARN/ERROR)
            step: 处理步骤
            message: 日志消息
            **kwargs: 额外数据
        """
        import json
        from datetime import datetime
        
        # 记录到文本日志
        log_func = getattr(self.logger, level.lower(), self.logger.info)
        log_func(f"[{step}] {message}")
        
        # 记录到 JSONL
        entry = {
            "ts": datetime.now().isoformat(),
            "level": level,
            "step": step,
            "msg": message,
            **kwargs
        }
        
        with open(self.execution_jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            
        # 错误单独记录
        if level == "ERROR":
            with open(self.errors_log, "a", encoding="utf-8") as f:
                f.write(f"{entry['ts']} [{step}] {message}\n")
                
    def log_api_call(
        self,
        api: str,
        model: str,
        input_data: dict,
        output: str,
        duration_ms: int,
        status: str
    ):
        """记录 API 调用"""
        import json
        from datetime import datetime
        
        entry = {
            "ts": datetime.now().isoformat(),
            "api": api,
            "model": model,
            "input": input_data,
            "output": output,
            "duration_ms": duration_ms,
            "status": status
        }
        
        with open(self.api_calls_jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            
    def info(self, step: str, message: str, **kwargs):
        """INFO 级别日志"""
        self.log("INFO", step, message, **kwargs)
        
    def warn(self, step: str, message: str, **kwargs):
        """WARN 级别日志"""
        self.log("WARN", step, message, **kwargs)
        
    def error(self, step: str, message: str, **kwargs):
        """ERROR 级别日志"""
        self.log("ERROR", step, message, **kwargs)
