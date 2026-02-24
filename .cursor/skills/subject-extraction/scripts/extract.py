#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Subject Extraction - 主体抠图脚本

从图片中抠出主体，移除背景

遵循 NAMING_SPEC v2.0:
- 输出命名: extract_{NNN}.png (递增，不覆盖)
- 调试文件: debug_{NNN}_{desc}.png
- 支持会话目录结构
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any
import json

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.logger import get_logger
from lib.utils.path_helper import PathHelper
from lib.utils.call_trace import check_and_warn

logger = get_logger(__name__)


class SubjectExtractor:
    """主体抠图器"""
    
    # 可用模型列表（按优先级排序）
    AVAILABLE_MODELS = [
        "birefnet",               # 高精度抠图（推荐，$0.087/次）
        "background-remover-851", # 快速背景移除（$0.00053/次，性价比高）
        "nano-banana",            # 智能编辑（备用）
    ]
    # 模型别名映射（兼容旧名称）
    MODEL_ALIASES = {
        "851-labs/background-remover": "background-remover-851",
        "bg-remover": "background-remover-851",
        "rembg": "birefnet",  # rembg 不存在，映射到 birefnet
    }
    # 已失效模型（无）
    DEPRECATED_MODELS = []
    
    def __init__(self, model: str = "birefnet"):
        # 处理模型别名（兼容旧名称）
        if model in self.MODEL_ALIASES:
            new_model = self.MODEL_ALIASES[model]
            logger.info(f"Model alias '{model}' -> '{new_model}'")
            model = new_model
        # 检查是否使用已失效的模型
        if model in self.DEPRECATED_MODELS:
            logger.warning(f"Model '{model}' is deprecated, using 'birefnet' instead")
            model = "birefnet"
        self.model = model
        self.api_client = None
        
    def initialize(self):
        """初始化 API 客户端"""
        try:
            from lib.api.replicate_client import ReplicateClient
            self.api_client = ReplicateClient()
            logger.info(f"Initialized with model: {self.model}")
        except (ImportError, ValueError, Exception) as e:
            logger.warning("ReplicateClient not available, using mock mode: %s", e)
            
    def extract(self, input_path: Path, output_path: Path, steps: int = 3) -> Dict[str, Any]:
        """
        执行抠图
        
        Returns:
            包含结果信息的字典
        """
        logger.info(f"Extracting subject from: {input_path}")
        
        # 检查是否需要跳过
        if self._should_skip(input_path):
            logger.info("Input already has transparency, skipping extraction")
            # 直接复制文件
            import shutil
            shutil.copy(input_path, output_path)
            return {
                "status": "skipped",
                "reason": "already_transparent",
                "output": str(output_path)
            }
            
        # 执行抠图
        is_mock_mode = False
        if self.api_client:
            result = self._call_api(input_path, steps)
            if result:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(result)
            else:
                # API 调用失败（返回 None）
                is_mock_mode = True
                logger.warning("⚠️ API 调用失败或超时，回退到 Mock 模式（原图复制，无抠图效果）")
                logger.warning("⚠️ 请检查: 1) REPLICATE_API_TOKEN 有效 2) 网络可访问 replicate.com")
                import shutil
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(input_path, output_path)
        else:
            # Mock 模式 - 明确警告用户
            is_mock_mode = True
            logger.warning("⚠️ MOCK MODE: API not available, copying original image WITHOUT extraction!")
            logger.warning("⚠️ To enable real extraction, ensure REPLICATE_API_TOKEN is configured")
            import shutil
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(input_path, output_path)
            
        # 验证结果
        validation = self._validate_result(output_path)
        
        # 根据模式返回不同状态
        if is_mock_mode:
            return {
                "status": "mock",
                "warning": "API not available - original image copied WITHOUT background removal",
                "output": str(output_path),
                "validation": validation
            }
        
        return {
            "status": "success" if validation["valid"] else "warning",
            "output": str(output_path),
            "validation": validation
        }
        
    def _should_skip(self, input_path: Path) -> bool:
        """检查是否应该跳过抠图"""
        try:
            from PIL import Image
            import numpy as np
            
            img = Image.open(input_path)
            if img.mode != "RGBA":
                return False
                
            alpha = np.array(img.split()[-1])
            background_ratio = np.sum(alpha == 0) / alpha.size
            
            # 如果已有超过 50% 的透明区域，跳过
            return background_ratio > 0.5
        except Exception as e:
            logger.warning(f"Skip check failed: {e}")
            return False
            
    def _call_api(self, input_path: Path, steps: int) -> Optional[bytes]:
        """调用抠图 API"""
        try:
            if self.model == "birefnet":
                # BiRefNet 高精度抠图
                from lib.api.models_config import get_model_id
                import replicate
                
                model_id = get_model_id("birefnet")
                image_uri = self.api_client._image_to_data_uri(input_path)
                
                output = replicate.run(model_id, input={"image": image_uri})
                return self.api_client._process_output_bytes(output)
            elif self.model == "background-remover-851":
                # 851 Labs 快速背景移除（性价比高）
                from lib.api.models_config import get_model_id
                import replicate
                
                model_id = get_model_id("background-remover-851")
                image_uri = self.api_client._image_to_data_uri(input_path)
                
                output = replicate.run(model_id, input={"image": image_uri})
                return self.api_client._process_output_bytes(output)
            elif self.model == "nano-banana":
                # 使用 nano-banana 智能抠图
                result = self.api_client.smart_extract(
                    image_path=str(input_path),
                    extract_prompt="extract the main subject with transparent background, remove all background",
                    model="nano-banana"
                )
                if result.get("status") == "success" and result.get("output"):
                    return Path(result["output"]).read_bytes()
                return None
            else:
                # 其他模型使用通用方法
                return self.api_client.remove_background(
                    image_path=str(input_path),
                    model=self.model,
                    steps=steps
                )
        except Exception as e:
            logger.error(f"API call failed: {e}")
            return None
            
    def _validate_result(self, output_path: Path) -> Dict[str, Any]:
        """验证抠图结果"""
        validation = {
            "valid": True,
            "alpha_ratio": None,
            "aspect_ratio": None,
            "warnings": []
        }
        
        try:
            from PIL import Image
            import numpy as np
            
            img = Image.open(output_path)
            if img.mode != "RGBA":
                img = img.convert("RGBA")
                
            alpha = np.array(img.split()[-1])
            width, height = img.size
            
            # Alpha 覆盖率
            alpha_ratio = np.sum(alpha > 0) / alpha.size
            validation["alpha_ratio"] = round(alpha_ratio, 4)
            
            if alpha_ratio < 0.05:
                validation["valid"] = False
                validation["warnings"].append("Alpha ratio too low (< 5%)")
            elif alpha_ratio > 0.60:
                validation["warnings"].append("Alpha ratio high (> 60%)")
                
            # 长宽比
            aspect_ratio = width / height
            validation["aspect_ratio"] = round(aspect_ratio, 2)
            
            if aspect_ratio < 0.6 or aspect_ratio > 1.8:
                validation["warnings"].append(f"Unusual aspect ratio: {aspect_ratio}")
                
        except Exception as e:
            logger.warning(f"Validation failed: {e}")
            validation["warnings"].append(f"Validation error: {str(e)}")
            
        return validation
        
    def extract_batch(self, input_files: List[Path], output_dir: Path, steps: int = 3) -> List[Dict]:
        """
        批量抠图（不覆盖模式）
        
        遵循 NAMING_SPEC v2.0:
        - 输出命名: extract_{NNN}.png
        - 每次执行生成新文件，不覆盖已有文件
        """
        results = []
        output_dir.mkdir(parents=True, exist_ok=True)
        
        for input_path in input_files:
            # 获取下一个序号
            seq = PathHelper.get_next_seq(output_dir, "extract")
            output_filename = PathHelper.step_result_filename("extract", seq)
            output_path = output_dir / output_filename
            
            result = self.extract(input_path, output_path, steps)
            result["input"] = str(input_path)
            result["seq"] = seq
            results.append(result)
            
        return results
    
    def extract_single(self, input_path: Path, output_dir: Path, steps: int = 3) -> Dict[str, Any]:
        """
        单文件抠图（不覆盖模式）
        
        自动生成输出文件名，返回包含序号的结果
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 获取下一个序号
        seq = PathHelper.get_next_seq(output_dir, "extract")
        output_filename = PathHelper.step_result_filename("extract", seq)
        output_path = output_dir / output_filename
        
        result = self.extract(input_path, output_path, steps)
        result["seq"] = seq
        result["relative_path"] = str(output_path.relative_to(output_dir.parent.parent)) if output_dir.parent.parent.exists() else str(output_path)
        
        return result


def main():
    # 检查调用来源（推荐通过 orchestrate.py --step extract 调用）
    check_and_warn("subject-extraction", "python orchestrate.py --step extract --session-id <session_id>")
    
    parser = argparse.ArgumentParser(description="Subject Extraction (NAMING_SPEC v2.0)")
    parser.add_argument("--input", nargs="+", required=True, help="Input image file(s)")
    parser.add_argument("--output", help="Output file path (for single input, ignores naming spec)")
    parser.add_argument("--output-dir", help="Output directory (uses naming spec: extract_{NNN}.png)")
    parser.add_argument("--model", default="birefnet", help="Model to use (birefnet, nano-banana)")
    parser.add_argument("--steps", type=int, default=3, help="Processing steps")
    
    args = parser.parse_args()
    
    extractor = SubjectExtractor(model=args.model)
    extractor.initialize()
    
    input_files = [Path(f) for f in args.input]
    
    if len(input_files) == 1 and args.output:
        # 单文件处理（指定输出路径，不使用命名规范）
        result = extractor.extract(input_files[0], Path(args.output), args.steps)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get("status") == "mock":
            sys.exit(1)
    elif args.output_dir:
        # 使用输出目录（遵循命名规范）
        output_dir = Path(args.output_dir)
        if len(input_files) == 1:
            result = extractor.extract_single(input_files[0], output_dir, args.steps)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            if result.get("status") == "mock":
                sys.exit(1)
        else:
            results = extractor.extract_batch(input_files, output_dir, args.steps)
            print(json.dumps(results, indent=2, ensure_ascii=False))
            if any(r.get("status") == "mock" for r in results):
                sys.exit(1)
    else:
        # 默认：使用当前目录
        output_dir = Path("output/extracted")
        results = extractor.extract_batch(input_files, output_dir, args.steps)
        print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
