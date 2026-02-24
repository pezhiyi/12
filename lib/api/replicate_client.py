#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Replicate API 客户端

封装 Replicate API 调用，支持多种图像处理任务：
- 图生图编辑（edit_image）
- 文本生图（generate_image）
- 智能抠图（smart_extract）
- 背景移除（remove_background）
- 图像增强（enhance_image）

使用通用参数映射系统，添加新模型只需在 models_config.py 中配置。
"""

import os
import base64
import time
import urllib.request
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from datetime import datetime

try:
    import replicate
    HAS_REPLICATE = True
except ImportError:
    HAS_REPLICATE = False

# 导入公共配置
from lib.utils.env_loader import get_replicate_token

from .models_config import (
    MODELS,
    MODEL_CAPABILITIES,
    ASPECT_RATIOS,
    STANDARD_PARAMS,
    get_model_id,
    get_model_cost,
    get_model_info,
    get_recommended_model,
    get_supported_params,
    get_param_defaults,
    check_budget,
    list_models,
    build_model_input,
    validate_params,
)


class ReplicateClient:
    """Replicate API 客户端"""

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
    # 工具方法
    # ============================================================
    
    def _image_to_data_uri(self, image_path: Union[str, Path]) -> str:
        """将图像转换为 data URI"""
        path = Path(image_path)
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
    
    def _download_image(self, url: str, output_path: Path) -> bool:
        """下载图像到本地"""
        try:
            urllib.request.urlretrieve(url, output_path)
            return True
        except Exception:
            return False
    
    def _process_output(self, output) -> Optional[str]:
        """处理 Replicate API 输出，返回 URL"""
        if output is None:
            return None
        
        if hasattr(output, 'url'):
            return output.url
        
        if isinstance(output, str):
            return output
        
        if isinstance(output, list) and len(output) > 0:
            item = output[0]
            if hasattr(item, 'url'):
                return item.url
            return str(item)
        
        try:
            for item in output:
                if hasattr(item, 'url'):
                    return item.url
                return str(item)
        except TypeError:
            pass
        
        return str(output)
    
    def _process_output_bytes(self, output) -> Optional[bytes]:
        """处理 Replicate API 输出，返回二进制数据"""
        if isinstance(output, str):
            # 如果是 URL，下载
            with urllib.request.urlopen(output) as response:
                return response.read()
        elif hasattr(output, 'read'):
            return output.read()
        else:
            return output
    
    # ============================================================
    # 模型信息方法
    # ============================================================
    
    def list_models(self) -> Dict[str, Dict[str, Any]]:
        """列出所有可用模型及其能力"""
        return list_models()
    
    def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """获取指定模型的详细信息"""
        return get_model_info(model_name)
    
    def get_supported_params(self, model_name: str) -> List[str]:
        """获取模型支持的参数列表"""
        return get_supported_params(model_name)
    
    def recommend_model(
        self,
        needs_text: bool = False,
        needs_4k: bool = False,
        needs_multi_image: bool = False,
        num_images: int = 1,
        needs_pro_editing: bool = False,
        needs_character_consistency: bool = False,
        needs_json_control: bool = False,
        budget_usd: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        根据需求推荐性价比最优的模型
        
        Args:
            needs_text: 是否需要文字渲染
            needs_4k: 是否需要 4K 输出
            needs_multi_image: 是否需要多图融合
            num_images: 参考图数量
            needs_pro_editing: 是否需要专业编辑（光照/景深等）
            needs_character_consistency: 是否需要角色一致性
            needs_json_control: 是否需要 JSON 精确控制
            budget_usd: 预算上限（USD）
        
        Returns:
            {"model": "xxx", "reason": "xxx", "cost_usd": 0.xx}
        """
        return get_recommended_model(
            needs_text=needs_text,
            needs_4k=needs_4k,
            needs_multi_image=needs_multi_image,
            num_images=num_images,
            needs_pro_editing=needs_pro_editing,
            needs_character_consistency=needs_character_consistency,
            needs_json_control=needs_json_control,
            budget_usd=budget_usd,
        )
    
    # ============================================================
    # 核心功能方法（使用通用参数构建）
    # ============================================================
    
    def edit_image(
        self,
        image_path: str,
        prompt: str,
        model: str = None,
        # === 标准参数（自动映射到模型特定参数） ===
        strength: float = None,
        size: str = None,
        aspect_ratio: str = None,
        width: int = None,
        height: int = None,
        seed: int = None,
        negative_prompt: str = None,
        guidance: float = None,
        steps: int = None,
        # === 输出参数 ===
        output_format: str = "png",
        output_dir: str = "outputs",
        output_filename: str = None,
        # === 控制参数 ===
        budget_usd: float = None,
        extra_params: dict = None,
    ) -> Dict[str, Any]:
        """
        图生图编辑 - 主要工作流程
        
        使用通用参数映射系统，自动处理不同模型的参数差异。
        
        Args:
            image_path: 输入图片路径
            prompt: 编辑指令
            model: 模型名称（默认 nano-banana）
            strength: 编辑强度 0-1
            size: 输出分辨率 "1K"/"2K"/"4K"
            aspect_ratio: 宽高比
            width: 自定义宽度
            height: 自定义高度
            seed: 随机种子
            negative_prompt: 负向提示词
            guidance: 引导强度
            steps: 推理步数
            output_format: 输出格式 png/jpg/webp
            output_dir: 输出目录
            output_filename: 自定义输出文件名
            budget_usd: 预算上限（USD）
            extra_params: 额外传递给 API 的参数
        
        Returns:
            结果字典，包含输出路径、费用信息、使用的参数
        """
        final_model = model or "nano-banana"
        
        # 预算检查
        budget_check = check_budget(final_model, budget_usd)
        if not budget_check["within_budget"]:
            return {
                "status": "budget_warning",
                "error": f"Model {final_model} costs ${budget_check['cost_usd']}, exceeds budget ${budget_usd}",
                "suggestion": budget_check.get("suggestion"),
            }
        
        # 验证输入文件
        input_file = Path(image_path)
        if not input_file.exists():
            return {"status": "error", "error": f"Input file not found: {image_path}"}
        
        # 获取模型信息
        model_id = get_model_id(final_model)
        estimated_cost = get_model_cost(final_model)
        
        # 转换图像
        image_uri = self._image_to_data_uri(input_file)
        
        # 使用通用函数构建 API 输入参数（自动处理参数映射）
        input_data = build_model_input(
            final_model,
            image=image_uri,
            prompt=prompt,
            strength=strength,
            size=size,
            aspect_ratio=aspect_ratio,
            width=width,
            height=height,
            seed=seed,
            negative_prompt=negative_prompt,
            guidance=guidance,
            steps=steps,
            output_format=output_format,
        )
        
        # 添加额外参数（直接传递，不经过映射）
        if extra_params:
            input_data.update(extra_params)
        
        # 参数验证（获取警告）
        validation = validate_params(
            final_model,
            strength=strength,
            size=size,
            aspect_ratio=aspect_ratio,
            width=width,
            height=height,
            seed=seed,
            negative_prompt=negative_prompt,
            guidance=guidance,
            steps=steps,
        )
        
        # 创建输出目录和文件名
        output_path_dir = Path(output_dir)
        output_path_dir.mkdir(parents=True, exist_ok=True)
        
        if output_filename:
            filename = output_filename
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"edit_{timestamp}.{output_format}"
        
        output_path = output_path_dir / filename
        
        # 调用 API
        try:
            start_time = time.time()
            output = replicate.run(model_id, input=input_data)
            duration_ms = int((time.time() - start_time) * 1000)
            
            image_url = self._process_output(output)
            if not image_url:
                return {"status": "error", "error": "No output from model"}
            
            # 下载图像
            if self._download_image(image_url, output_path):
                result = {
                    "status": "success",
                    "output": str(output_path),
                    "url": image_url,
                    "duration_ms": duration_ms,
                    "cost": {
                        "model": final_model,
                        "estimated_usd": estimated_cost,
                        "budget_usd": budget_usd,
                        "within_budget": budget_usd is None or estimated_cost <= budget_usd,
                    },
                    "params_used": {
                        "input": str(input_file),
                        "prompt": prompt,
                        "model": final_model,
                        "strength": strength,
                        "size": size,
                        "aspect_ratio": aspect_ratio,
                        "width": width,
                        "height": height,
                        "seed": seed,
                        "negative_prompt": negative_prompt,
                        "guidance": guidance,
                        "steps": steps,
                    },
                    "api_input": input_data,  # 实际传给 API 的参数
                }
                
                # 添加参数警告
                if validation["warnings"]:
                    result["warnings"] = validation["warnings"]
                
                return result
            else:
                return {
                    "status": "success",
                    "output": None,
                    "url": image_url,
                    "note": "Image URL available but download failed"
                }
                
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def generate_image(
        self,
        prompt: str,
        model: str = None,
        # === 标准参数 ===
        aspect_ratio: str = None,
        width: int = None,
        height: int = None,
        size: str = None,
        seed: int = None,
        negative_prompt: str = None,
        guidance: float = None,
        steps: int = None,
        num_outputs: int = None,
        # === 输出参数 ===
        output_format: str = "png",
        output_dir: str = "outputs",
        output_filename: str = None,
        # === 控制参数 ===
        budget_usd: float = None,
        extra_params: dict = None,
    ) -> Dict[str, Any]:
        """
        文本生图
        
        使用通用参数映射系统，自动处理不同模型的参数差异。
        
        Args:
            prompt: 图像描述
            model: 模型名称（默认 flux-1.1-pro）
            aspect_ratio: 宽高比
            width: 自定义宽度
            height: 自定义高度
            size: 输出分辨率（仅 Pro 模型）
            seed: 随机种子
            negative_prompt: 负向提示词
            guidance: 引导强度
            steps: 推理步数
            num_outputs: 生成数量
            output_format: 输出格式
            output_dir: 输出目录
            output_filename: 自定义输出文件名
            budget_usd: 预算上限（USD）
            extra_params: 额外参数
        
        Returns:
            结果字典
        """
        final_model = model or "flux-1.1-pro"
        
        # 预算检查
        budget_check = check_budget(final_model, budget_usd)
        if not budget_check["within_budget"]:
            return {
                "status": "budget_warning",
                "error": f"Model {final_model} costs ${budget_check['cost_usd']}, exceeds budget ${budget_usd}",
                "suggestion": budget_check.get("suggestion"),
            }
        
        # 获取模型信息
        model_id = get_model_id(final_model)
        estimated_cost = get_model_cost(final_model)
        
        # 计算尺寸（如果需要）
        if width and height:
            w, h = width, height
        elif aspect_ratio and aspect_ratio in ASPECT_RATIOS:
            w, h = ASPECT_RATIOS[aspect_ratio]
        else:
            w, h = 1024, 1024
            aspect_ratio = aspect_ratio or "1:1"
        
        # 使用通用函数构建 API 输入参数
        input_data = build_model_input(
            final_model,
            prompt=prompt,
            aspect_ratio=aspect_ratio,
            width=w if width else None,  # 只有明确指定时才传
            height=h if height else None,
            size=size,
            seed=seed,
            negative_prompt=negative_prompt,
            guidance=guidance,
            steps=steps,
            num_outputs=num_outputs,
            output_format=output_format,
        )
        
        # 添加额外参数
        if extra_params:
            input_data.update(extra_params)
        
        # 参数验证
        validation = validate_params(
            final_model,
            aspect_ratio=aspect_ratio,
            width=width,
            height=height,
            size=size,
            seed=seed,
            negative_prompt=negative_prompt,
            guidance=guidance,
            steps=steps,
            num_outputs=num_outputs,
        )
        
        # 创建输出目录和文件名
        output_path_dir = Path(output_dir)
        output_path_dir.mkdir(parents=True, exist_ok=True)
        
        if output_filename:
            filename = output_filename
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"gen_{timestamp}.{output_format}"
        
        output_path = output_path_dir / filename
        
        # 调用 API
        try:
            start_time = time.time()
            output = replicate.run(model_id, input=input_data)
            duration_ms = int((time.time() - start_time) * 1000)
            
            image_url = self._process_output(output)
            if not image_url:
                return {"status": "error", "error": "No output from model"}
            
            # 下载图像
            if self._download_image(image_url, output_path):
                result = {
                    "status": "success",
                    "output": str(output_path),
                    "url": image_url,
                    "duration_ms": duration_ms,
                    "cost": {
                        "model": final_model,
                        "estimated_usd": estimated_cost,
                        "budget_usd": budget_usd,
                        "within_budget": budget_usd is None or estimated_cost <= budget_usd,
                    },
                    "params_used": {
                        "prompt": prompt,
                        "model": final_model,
                        "aspect_ratio": aspect_ratio,
                        "width": w,
                        "height": h,
                        "size": size,
                        "seed": seed,
                        "negative_prompt": negative_prompt,
                        "guidance": guidance,
                        "steps": steps,
                        "num_outputs": num_outputs,
                    },
                    "api_input": input_data,
                }
                
                if validation["warnings"]:
                    result["warnings"] = validation["warnings"]
                
                return result
            else:
                return {
                    "status": "success",
                    "output": None,
                    "url": image_url,
                    "note": "Image URL available but download failed"
                }
                
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def smart_extract(
        self,
        image_path: str,
        extract_prompt: str = "extract the main subject with transparent background",
        model: str = None,
        output_format: str = "png",
        output_dir: str = "outputs",
        output_filename: str = None,
        budget_usd: float = None,
    ) -> Dict[str, Any]:
        """
        智能抠图 - 使用 AI 理解语义进行抠图
        
        可以指定抠取特定部位，如：
        - "extract the person's head"（抠头部）
        - "extract the face only"（抠脸部）
        - "extract the dog"（抠狗）
        - "extract the product"（抠产品）
        
        Args:
            image_path: 输入图片路径
            extract_prompt: 抠图指令（描述要抠取的内容）
            model: 模型名称（默认 nano-banana）
            output_format: 输出格式
            output_dir: 输出目录
            output_filename: 自定义输出文件名
            budget_usd: 预算上限
        
        Returns:
            结果字典
        """
        full_prompt = f"{extract_prompt}, output as PNG with transparent background"
        
        return self.edit_image(
            image_path=image_path,
            prompt=full_prompt,
            model=model or "nano-banana",
            output_format=output_format,
            output_dir=output_dir,
            output_filename=output_filename,
            budget_usd=budget_usd,
        )
    
    # ============================================================
    # 原有方法（保持向后兼容，使用通用参数构建）
    # ============================================================
    
    def remove_background(
        self,
        image_path: str,
        model: str = None,
        steps: int = None,
    ) -> Optional[bytes]:
        """
        移除图片背景（向后兼容方法）
        
        Args:
            image_path: 输入图片路径
            model: 使用的模型（默认 birefnet，高精度抠图）
            steps: 处理步骤数（仅部分模型支持）
            
        Returns:
            处理后的图片二进制数据
        """
        # 注意：851-labs/background-remover 已失效，默认使用 birefnet
        final_model = model or "birefnet"
        model_id = get_model_id(final_model)
        
        # 转换图像
        image_uri = self._image_to_data_uri(image_path)
        
        # 使用通用参数构建
        input_data = build_model_input(
            final_model,
            image=image_uri,
            steps=steps,
        )
        
        try:
            output = replicate.run(model_id, input=input_data)
            return self._process_output_bytes(output)
        except Exception as e:
            raise RuntimeError(f"Background removal failed: {e}")
            
    def enhance_image(
        self,
        image_path: str,
        model: str = None,
        upscale: float = None,
        face_restore: bool = None,
    ) -> Optional[bytes]:
        """
        增强图片质量（向后兼容方法）
        
        Args:
            image_path: 输入图片路径
            model: 使用的模型（默认 real-esrgan）
            upscale: 放大倍数（标准参数名）
            face_restore: 人脸修复
            
        Returns:
            处理后的图片二进制数据
        """
        final_model = model or "real-esrgan"
        model_id = get_model_id(final_model)
        
        # 转换图像
        image_uri = self._image_to_data_uri(image_path)
        
        # 使用通用参数构建（自动映射 upscale -> scale）
        input_data = build_model_input(
            final_model,
            image=image_uri,
            upscale=upscale,
            face_restore=face_restore,
        )
        
        try:
            output = replicate.run(model_id, input=input_data)
            return self._process_output_bytes(output)
        except Exception as e:
            raise RuntimeError(f"Image enhancement failed: {e}")
            
    def run_model(
        self,
        model: str,
        input_data: Dict[str, Any] = None,
        **kwargs
    ) -> Any:
        """
        运行任意模型（通用方法）
        
        可以直接传入 input_data，或使用标准参数名通过 kwargs 传入。
        
        Args:
            model: 模型 ID 或名称
            input_data: 直接传递的输入数据（优先使用）
            **kwargs: 标准参数（会自动映射）
            
        Returns:
            模型输出
        """
        model_id = get_model_id(model)
        
        # 如果提供了 input_data，直接使用
        if input_data:
            final_input = input_data
        else:
            # 使用通用参数构建
            final_input = build_model_input(model, **kwargs)
        
        try:
            return replicate.run(model_id, input=final_input)
        except Exception as e:
            raise RuntimeError(f"Model run failed: {e}")
