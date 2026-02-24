#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
字体管理器

管理和加载字体
"""

import json
from pathlib import Path
from typing import Optional, Dict, Any


class FontManager:
    """字体管理器"""
    
    # 默认字体优先级
    DEFAULT_FONTS = [
        "SourceHanSans-Regular.ttf",
        "NotoSansCJK-Regular.ttc",
        "arial.ttf",
        "Arial.ttf",
        "DejaVuSans.ttf"
    ]
    
    def __init__(self, fonts_dir: Path = None):
        """
        初始化字体管理器
        
        Args:
            fonts_dir: 字体目录路径
        """
        self.fonts_dir = fonts_dir
        self.fonts_config = {}
        self.loaded_fonts = {}
        
        if fonts_dir:
            self._load_config()
            
    def _load_config(self):
        """加载字体配置"""
        config_path = self.fonts_dir / "fonts.json"
        if config_path.exists():
            self.fonts_config = json.loads(
                config_path.read_text(encoding="utf-8")
            )
            
    def get_font(
        self,
        size: int = 48,
        style: str = "default",
        language: str = None
    ) -> Any:
        """
        获取字体
        
        Args:
            size: 字体大小
            style: 字体样式
            language: 语言代码 (zh/en/ru/...)
            
        Returns:
            PIL ImageFont 对象
        """
        try:
            from PIL import ImageFont
        except ImportError:
            return None
            
        # 查找字体文件
        font_file = self._find_font_file(style, language)
        
        if font_file:
            cache_key = (str(font_file), size)
            if cache_key not in self.loaded_fonts:
                try:
                    self.loaded_fonts[cache_key] = ImageFont.truetype(
                        str(font_file), size
                    )
                except Exception:
                    self.loaded_fonts[cache_key] = ImageFont.load_default()
            return self.loaded_fonts[cache_key]
        else:
            # 尝试系统字体
            for font_name in self.DEFAULT_FONTS:
                try:
                    return ImageFont.truetype(font_name, size)
                except:
                    continue
            return ImageFont.load_default()
            
    def _find_font_file(
        self,
        style: str,
        language: str = None
    ) -> Optional[Path]:
        """查找字体文件"""
        if not self.fonts_dir:
            return None
            
        # 从配置查找
        if language and language in self.fonts_config:
            font_name = self.fonts_config[language]
            font_path = self.fonts_dir / font_name
            if font_path.exists():
                return font_path
                
        if style in self.fonts_config:
            font_name = self.fonts_config[style]
            font_path = self.fonts_dir / font_name
            if font_path.exists():
                return font_path
                
        if "default" in self.fonts_config:
            font_name = self.fonts_config["default"]
            font_path = self.fonts_dir / font_name
            if font_path.exists():
                return font_path
                
        # 查找目录中的字体
        for ext in [".ttf", ".otf", ".ttc"]:
            fonts = list(self.fonts_dir.glob(f"*{ext}"))
            if fonts:
                return fonts[0]
                
        return None
        
    def list_fonts(self) -> list:
        """列出所有可用字体"""
        fonts = []
        
        if self.fonts_dir and self.fonts_dir.exists():
            for ext in [".ttf", ".otf", ".ttc"]:
                for font_file in self.fonts_dir.glob(f"*{ext}"):
                    fonts.append({
                        "name": font_file.stem,
                        "path": str(font_file),
                        "extension": ext
                    })
                    
        return fonts


def detect_language(text: str) -> str:
    """
    检测文字语言
    
    Args:
        text: 文字内容
        
    Returns:
        语言代码
    """
    # 简单检测
    for char in text:
        code = ord(char)
        
        # 中文
        if 0x4E00 <= code <= 0x9FFF:
            return "zh"
            
        # 日文假名
        if 0x3040 <= code <= 0x30FF:
            return "ja"
            
        # 韩文
        if 0xAC00 <= code <= 0xD7AF:
            return "ko"
            
        # 俄文
        if 0x0400 <= code <= 0x04FF:
            return "ru"
            
    return "en"
