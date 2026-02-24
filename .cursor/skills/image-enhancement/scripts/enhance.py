#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Image Enhancement - 图片增强脚本

使用 AI 增强图片质量
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Dict, Any

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.logger import get_logger

logger = get_logger(__name__)


class ImageEnhancer:
    """图片增强器"""
    
    MODELS = {
        "real-esrgan": "nightmareai/real-esrgan",
        "gfpgan": "tencentarc/gfpgan",
        "swinir": "mv-lab/swinir"
    }
    
    def __init__(self, model: str = "real-esrgan"):
        self.model_name = model
        self.model_id = self.MODELS.get(model, self.MODELS["real-esrgan"])
        self.api_client = None
        
    def initialize(self):
        """初始化 API 客户端"""
        try:
            from lib.api.replicate_client import ReplicateClient
            self.api_client = ReplicateClient()
            logger.info(f"Initialized with model: {self.model_name}")
        except ImportError:
            logger.warning("ReplicateClient not available, using mock mode")
            
    def enhance(
        self,
        input_path: Path,
        output_path: Path,
        scale: int = 2
    ) -> Dict[str, Any]:
        """
        增强图片
        
        Args:
            input_path: 输入图片路径
            output_path: 输出图片路径
            scale: 放大倍数
            
        Returns:
            包含结果信息的字典
        """
        logger.info(f"Enhancing: {input_path} with scale={scale}")
        
        if self.api_client:
            try:
                result = self.api_client.enhance_image(
                    image_path=str(input_path),
                    model=self.model_id,
                    scale=scale
                )
                if result:
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    output_path.write_bytes(result)
                    return {
                        "status": "success",
                        "output": str(output_path),
                        "model": self.model_name,
                        "scale": scale
                    }
            except Exception as e:
                logger.error(f"Enhancement failed: {e}")
                return {
                    "status": "error",
                    "error": str(e)
                }
        else:
            # Mock 模式：简单复制
            logger.warning("Mock mode: using Pillow resize")
            self._mock_enhance(input_path, output_path, scale)
            return {
                "status": "success",
                "output": str(output_path),
                "model": "mock",
                "scale": scale
            }
            
    def _mock_enhance(self, input_path: Path, output_path: Path, scale: int):
        """Mock 增强（使用 Pillow）"""
        try:
            from PIL import Image
            
            img = Image.open(input_path)
            new_size = (img.width * scale, img.height * scale)
            enhanced = img.resize(new_size, Image.Resampling.LANCZOS)
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            enhanced.save(output_path, "PNG")
            
            logger.info(f"Mock enhanced: {img.size} -> {enhanced.size}")
        except Exception as e:
            logger.error(f"Mock enhance failed: {e}")
            # 直接复制
            import shutil
            shutil.copy(input_path, output_path)


def main():
    parser = argparse.ArgumentParser(description="Image Enhancement")
    parser.add_argument("--input", required=True, help="Input image file")
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--scale", type=int, default=2, help="Upscale factor")
    parser.add_argument("--model", default="real-esrgan", 
                       choices=["real-esrgan", "gfpgan", "swinir"],
                       help="Enhancement model")
    
    args = parser.parse_args()
    
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else input_path.with_stem(f"{input_path.stem}_enhanced")
    
    enhancer = ImageEnhancer(model=args.model)
    enhancer.initialize()
    
    result = enhancer.enhance(input_path, output_path, args.scale)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
