#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Replicate 模型配置

公共模型配置文件，供 replicate_client.py 和 skill 脚本共享使用。
包含：模型映射、能力配置、费用信息、参数映射、推荐逻辑。

设计原则：
- 添加新模型只需在配置中添加条目
- 自动处理参数名差异（如 strength vs prompt_strength vs image_prompt_strength）
- 自动过滤模型不支持的参数
- 支持参数默认值和验证
"""

from typing import Dict, Any, Optional, List

# ============================================================
# 标准参数定义（用户/Agent 使用这些名称）
# ============================================================

STANDARD_PARAMS: Dict[str, Dict[str, Any]] = {
    # === 输入类 ===
    "image": {
        "type": "image",
        "description": "输入图片（路径或 data URI）",
    },
    "mask": {
        "type": "image",
        "description": "遮罩图片（用于局部编辑）",
    },
    "reference_images": {
        "type": "image_list",
        "description": "参考图片列表（用于多图融合）",
    },
    
    # === 提示类 ===
    "prompt": {
        "type": "str",
        "required": True,
        "description": "正向提示词/编辑指令",
    },
    "negative_prompt": {
        "type": "str",
        "description": "负向提示词（不想要的内容）",
    },
    
    # === 尺寸类 ===
    "width": {
        "type": "int",
        "range": [64, 4096],
        "description": "输出宽度（像素）",
    },
    "height": {
        "type": "int",
        "range": [64, 4096],
        "description": "输出高度（像素）",
    },
    "size": {
        "type": "enum",
        "values": ["1K", "2K", "4K"],
        "description": "输出分辨率等级",
    },
    "aspect_ratio": {
        "type": "enum",
        "values": ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"],
        "description": "宽高比",
    },
    
    # === 控制类 ===
    "strength": {
        "type": "float",
        "range": [0, 1],
        "default": 0.8,
        "description": "编辑强度（0=无变化，1=完全重绘）",
    },
    "guidance": {
        "type": "float",
        "range": [1, 30],
        "default": 7.5,
        "description": "引导强度/CFG Scale",
    },
    "steps": {
        "type": "int",
        "range": [1, 150],
        "default": 30,
        "description": "推理步数",
    },
    "seed": {
        "type": "int",
        "description": "随机种子（用于复现结果）",
    },
    
    # === 输出类 ===
    "output_format": {
        "type": "enum",
        "values": ["png", "jpg", "webp"],
        "default": "png",
        "description": "输出图片格式",
    },
    "quality": {
        "type": "int",
        "range": [1, 100],
        "description": "输出质量（1-100）",
    },
    "num_outputs": {
        "type": "int",
        "range": [1, 4],
        "default": 1,
        "description": "生成图片数量",
    },
    
    # === 特殊功能 ===
    "upscale": {
        "type": "float",
        "range": [1, 4],
        "default": 2,
        "description": "放大倍数",
    },
    "face_restore": {
        "type": "bool",
        "default": False,
        "description": "人脸修复",
    },
}

# ============================================================
# 模型 ID 映射
# ============================================================

MODELS = {
    # === 图生图编辑模型 ===
    "nano-banana": "google/nano-banana",
    "nano-banana-pro": "google/nano-banana-pro",
    "flux-2-pro": "black-forest-labs/flux-2-pro",
    "flux-1.1-pro": "black-forest-labs/flux-1.1-pro",
    "flux-dev": "black-forest-labs/flux-dev",
    "sdxl": "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
    "img2img": "stability-ai/stable-diffusion-img2img:15a3689ee13b0d2616e98820eca31d4c3abcd36672df6afce5cb6feb1d66087d",
    
    # === 文生图模型 ===
    "flux-schnell": "black-forest-labs/flux-schnell",
    
    # === 专用模型 ===
    # 背景移除模型
    "background-remover-851": "851-labs/background-remover:a029dff38972b5fda4ec5d75d7d1cd25aeff621d2cf4946a41055d7db66b80bc",
    "real-esrgan": "nightmareai/real-esrgan",
    # birefnet 需要使用版本 ID 才能正常工作
    "birefnet": "men1scus/birefnet:f74986db0355b58403ed20963af156525e2891ea3c2d499bfbfb2a28cd87c5d7",
    # 图像理解（VLM，非编辑）
    "isaac-0.1": "perceptron-ai-inc/isaac-0.1",
}

# ============================================================
# 模型能力与费用配置（含参数映射）
# ============================================================

MODEL_CAPABILITIES: Dict[str, Dict[str, Any]] = {
    "nano-banana-pro": {
        "name": "Nano Banana Pro (Gemini 3 Pro)",
        "cost_usd": 0.08,
        "speed_seconds": "10-15",
        "quality_tier": "professional",
        # 核心能力
        "text_rendering": "excellent",
        "max_resolution": "4K",
        "max_images": 14,
        "max_people_consistency": 5,
        "advanced_editing": [
            "camera_angle", "lighting", "color_grading",
            "depth_of_field", "masked_editing",
        ],
        "realtime_info": True,
        "watermark": "SynthID",
        "best_for": [
            "精确文字渲染（海报、Logo、多语言）",
            "4K 高清输出",
            "多图融合（最多14张素材）",
            "专业编辑（光照、景深、色彩）",
        ],
        # === 参数映射 ===
        # 注意：nano-banana 系列使用 image_input（数组格式）
        "param_mapping": {
            "image": "image_input",
            "prompt": "prompt",
            "aspect_ratio": "aspect_ratio",
            "size": "size",
            "seed": "seed",
            "reference_images": "reference_images",
        },
        "supported_params": ["image", "prompt", "aspect_ratio", "size", "seed", "reference_images"],
        "defaults": {},
        "image_as_array": True,  # 标记 image 需要包装成数组
    },
    
    "nano-banana": {
        "name": "Nano Banana (Gemini 2.5 Flash)",
        "cost_usd": 0.02,
        "speed_seconds": "5-10",
        "quality_tier": "standard",
        "text_rendering": "good",
        "max_resolution": "1K",
        "max_images": 3,
        "best_for": [
            "快速编辑（背景替换、调色）",
            "简单文字添加",
            "对话式编辑指令",
            "日常设计任务",
        ],
        # === 参数映射 ===
        # 注意：nano-banana 系列使用 image_input（数组格式）
        "param_mapping": {
            "image": "image_input",
            "prompt": "prompt",
            "aspect_ratio": "aspect_ratio",
            "seed": "seed",
            "reference_images": "reference_images",
        },
        "supported_params": ["image", "prompt", "aspect_ratio", "seed", "reference_images"],
        "defaults": {},
        "image_as_array": True,  # 标记 image 需要包装成数组
    },
    
    "flux-2-pro": {
        "name": "FLUX 2 Pro",
        "cost_usd": 0.045,
        "cost_per_run": 0.015,
        "cost_per_megapixel_input": 0.015,
        "cost_per_megapixel_output": 0.015,
        "speed_seconds": "8-15",
        "quality_tier": "professional",
        "text_rendering": "excellent",
        "max_resolution": "4MP",
        "max_images": 8,
        "character_consistency": True,
        "json_prompting": True,
        "advanced_editing": [
            "camera_angle", "lighting", "color_palette",
            "composition", "masked_editing",
        ],
        "best_for": [
            "精确文字渲染（排版、信息图、UI）",
            "角色/产品一致性（最多8图参考）",
            "自然语言图像编辑",
            "照片级真实感",
        ],
        "note": "不支持负向 prompt，用正向描述代替",
        # === 参数映射 ===
        "param_mapping": {
            "image": "input_images",  # 修复：Flux API 使用 input_images 参数
            "prompt": "prompt",
            "aspect_ratio": "aspect_ratio",
            "seed": "seed",
            "guidance": "guidance",
            "steps": "steps",
            "width": "width",
            "height": "height",
            "output_format": "output_format",
        },
        "supported_params": ["image", "prompt", "aspect_ratio", "seed", "guidance", "steps", "width", "height", "output_format"],
        "defaults": {
            "guidance": 3.5,
            "steps": 28,
        },
        "image_as_array": True,  # 修复：Flux API 要求 input_images 为数组格式
    },
    
    "flux-1.1-pro": {
        "name": "FLUX 1.1 Pro",
        "cost_usd": 0.04,
        "speed_seconds": "8-12",
        "quality_tier": "high",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 1,
        "best_for": [
            "高质量艺术效果",
            "创意风格编辑",
            "单图编辑",
        ],
        "note": "不支持文字渲染，不支持多图参考，仅支持 image_prompt_strength（而非 strength）",
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",  # 字符串格式（data URI），非数组
            "prompt": "prompt",
            "strength": "image_prompt_strength",  # FLUX 1.x 特有参数名
            "aspect_ratio": "aspect_ratio",
            "seed": "seed",
            "output_format": "output_format",
        },
        "supported_params": ["image", "prompt", "strength", "aspect_ratio", "seed", "output_format"],
        "defaults": {
            "strength": 0.8,
        },
        "image_as_array": False,  # Flux 1.1 Pro 使用字符串格式（非数组）
    },
    
    "flux-dev": {
        "name": "FLUX Dev",
        "cost_usd": 0.025,
        "speed_seconds": "10-20",
        "quality_tier": "standard",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 1,
        "best_for": [
            "开发测试",
            "灵活配置",
        ],
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",  # Flux Dev 使用 image 参数（字符串，非数组）
            "prompt": "prompt",
            "strength": "image_prompt_strength",
            "width": "width",
            "height": "height",
            "guidance": "guidance",
            "steps": "num_inference_steps",
            "seed": "seed",
            "output_format": "output_format",
        },
        "supported_params": ["image", "prompt", "strength", "width", "height", "guidance", "steps", "seed", "output_format"],
        "defaults": {
            "strength": 0.8,
            "guidance": 3.5,
            "steps": 28,
        },
        "image_as_array": False,  # Flux Dev 不需要数组格式
    },
    
    "flux-schnell": {
        "name": "FLUX Schnell",
        "cost_usd": 0.003,
        "speed_seconds": "2-4",
        "quality_tier": "basic",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 0,
        "best_for": [
            "快速预览",
            "草图测试",
            "低成本验证",
        ],
        # === 参数映射 ===
        "param_mapping": {
            "prompt": "prompt",
            "aspect_ratio": "aspect_ratio",
            "seed": "seed",
            "output_format": "output_format",
            "num_outputs": "num_outputs",
        },
        "supported_params": ["prompt", "aspect_ratio", "seed", "output_format", "num_outputs"],
        "defaults": {
            "num_outputs": 1,
        },
        "image_as_array": False,  # Flux Schnell 为纯生成模型，不接收 image 参数
    },
    
    "sdxl": {
        "name": "Stable Diffusion XL",
        "cost_usd": 0.01,
        "speed_seconds": "5-10",
        "quality_tier": "standard",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 1,
        "best_for": [
            "通用图像生成",
            "艺术风格",
        ],
        # === 参数映射 ===
        "param_mapping": {
            "prompt": "prompt",
            "negative_prompt": "negative_prompt",
            "width": "width",
            "height": "height",
            "guidance": "guidance_scale",
            "steps": "num_inference_steps",
            "seed": "seed",
            "num_outputs": "num_outputs",
        },
        "supported_params": ["prompt", "negative_prompt", "width", "height", "guidance", "steps", "seed", "num_outputs"],
        "defaults": {
            "width": 1024,
            "height": 1024,
            "guidance": 7.5,
            "steps": 30,
            "num_outputs": 1,
        },
    },
    
    "img2img": {
        "name": "Stable Diffusion img2img",
        "cost_usd": 0.005,
        "speed_seconds": "3-6",
        "quality_tier": "basic",
        "text_rendering": "poor",
        "max_resolution": "1K",
        "max_images": 1,
        "best_for": [
            "风格迁移测试",
            "艺术化效果",
            "低成本快速验证",
        ],
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",
            "prompt": "prompt",
            "negative_prompt": "negative_prompt",
            "strength": "prompt_strength",  # SD img2img 特有参数名
            "width": "width",
            "height": "height",
            "guidance": "guidance_scale",
            "steps": "num_inference_steps",
            "seed": "seed",
            "num_outputs": "num_outputs",
        },
        "supported_params": ["image", "prompt", "negative_prompt", "strength", "width", "height", "guidance", "steps", "seed", "num_outputs"],
        "defaults": {
            "strength": 0.75,
            "guidance": 7.5,
            "steps": 30,
            "num_outputs": 1,
        },
    },
    
    "background-remover-851": {
        "name": "851 Labs Background Remover",
        "cost_usd": 0.00053,  # $0.00053/run, ~1886 runs/$1
        "speed_seconds": "2-3",
        "quality_tier": "standard",
        "best_for": ["快速背景移除", "批量处理", "简单背景"],
        # === 官方文档 ===
        "docs_url": "https://replicate.com/851-labs/background-remover",
        "version_id": "a029dff38972b5fda4ec5d75d7d1cd25aeff621d2cf4946a41055d7db66b80bc",
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",
        },
        "supported_params": ["image"],
        "defaults": {},
    },
    
    "real-esrgan": {
        "name": "Real-ESRGAN",
        "cost_usd": 0.01,
        "speed_seconds": "3-8",
        "quality_tier": "standard",
        "best_for": ["图像放大", "质量增强"],
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",
            "upscale": "scale",  # Real-ESRGAN 用 scale
            "face_restore": "face_enhance",
        },
        "supported_params": ["image", "upscale", "face_restore"],
        "defaults": {
            "upscale": 2,
            "face_restore": False,
        },
    },
    
    "birefnet": {
        "name": "BiRefNet (High-Resolution Segmentation)",
        "cost_usd": 0.087,  # ~11 runs/$1
        "speed_seconds": "7-62",
        "quality_tier": "professional",
        "best_for": ["高分辨率抠图", "精细边缘处理", "透明PNG输出"],
        # === 官方文档 ===
        "docs_url": "https://replicate.com/men1scus/birefnet",
        "version_id": "f74986db0355b58403ed20963af156525e2891ea3c2d499bfbfb2a28cd87c5d7",
        # === 参数映射 ===
        "param_mapping": {
            "image": "image",
        },
        "supported_params": ["image"],
        "defaults": {},
    },
    
    "isaac-0.1": {
        "name": "Isaac 0.1 (Vision-Language Model)",
        "cost_usd": 0.01,
        "speed_seconds": "2-5",
        "quality_tier": "standard",
        "type": "understanding",
        "best_for": ["图像分析", "位置检测", "内容理解", "质量验收"],
        "param_mapping": {
            "image": "image",
            "prompt": "prompt",
        },
        "supported_params": ["image", "prompt"],
        "defaults": {},
    },
}

# 性价比排序（从便宜到贵）
COST_RANKING = ["flux-schnell", "img2img", "real-esrgan", "isaac-0.1", "nano-banana", "flux-dev", "flux-1.1-pro", "flux-2-pro", "birefnet", "nano-banana-pro"]

# 宽高比到尺寸映射 (基于 1024)
ASPECT_RATIOS = {
    "1:1": (1024, 1024),
    "2:3": (832, 1248),
    "3:2": (1248, 832),
    "3:4": (896, 1152),
    "4:3": (1152, 896),
    "4:5": (896, 1120),
    "5:4": (1120, 896),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "21:9": (1536, 640),
}


# ============================================================
# 通用参数构建函数
# ============================================================

def build_model_input(
    model_name: str,
    **kwargs
) -> Dict[str, Any]:
    """
    根据模型配置自动构建 API 输入参数
    
    - 自动过滤模型不支持的参数
    - 自动映射参数名（标准名 -> API 参数名）
    - 自动填充默认值
    - 自动处理特殊格式（如 nano-banana 的 image_input 数组）
    
    Args:
        model_name: 模型名称
        **kwargs: 标准参数（使用 STANDARD_PARAMS 中定义的名称）
    
    Returns:
        适配该模型的 API 输入字典
    
    Example:
        >>> build_model_input("img2img", image=img_uri, prompt="test", strength=0.7)
        {"image": img_uri, "prompt": "test", "prompt_strength": 0.7}  # 自动映射 strength -> prompt_strength
        
        >>> build_model_input("nano-banana", image=img_uri, prompt="edit")
        {"image_input": [img_uri], "prompt": "edit"}  # 自动包装成数组
    """
    config = MODEL_CAPABILITIES.get(model_name, {})
    mapping = config.get("param_mapping", {})
    supported = set(config.get("supported_params", []))
    defaults = config.get("defaults", {})
    image_as_array = config.get("image_as_array", False)  # 是否需要将 image 包装成数组
    
    # 从默认值开始构建
    input_data = {}
    for param, default_value in defaults.items():
        if param in supported:
            api_name = mapping.get(param, param)
            input_data[api_name] = default_value
    
    # 用用户提供的值覆盖
    for param, value in kwargs.items():
        if value is not None:
            if param in supported:
                api_name = mapping.get(param, param)
                # 特殊处理：如果是 image 参数且需要数组格式
                if param == "image" and image_as_array:
                    # 如果已经是数组则保持，否则包装成数组
                    if isinstance(value, list):
                        input_data[api_name] = value
                    else:
                        input_data[api_name] = [value]
                else:
                    input_data[api_name] = value
            # 如果参数不在支持列表但在映射中也接受（用于扩展）
            elif param in mapping:
                api_name = mapping[param]
                input_data[api_name] = value
    
    return input_data


def validate_params(model_name: str, **kwargs) -> Dict[str, Any]:
    """
    验证参数，返回验证结果
    
    Args:
        model_name: 模型名称
        **kwargs: 要验证的参数
    
    Returns:
        {
            "valid": True/False,
            "warnings": ["param1 not supported", ...],
            "errors": ["param2 value out of range", ...],
        }
    """
    config = MODEL_CAPABILITIES.get(model_name, {})
    supported = set(config.get("supported_params", []))
    
    warnings = []
    errors = []
    
    for param, value in kwargs.items():
        if value is None:
            continue
            
        # 检查是否支持
        if param not in supported:
            warnings.append(f"Parameter '{param}' not supported by {model_name}, will be ignored")
            continue
        
        # 检查参数值范围（如果定义了）
        param_def = STANDARD_PARAMS.get(param, {})
        param_range = param_def.get("range")
        if param_range and isinstance(value, (int, float)):
            if value < param_range[0] or value > param_range[1]:
                errors.append(f"Parameter '{param}' value {value} out of range {param_range}")
        
        # 检查枚举值（如果定义了）
        param_values = param_def.get("values")
        if param_values and value not in param_values:
            errors.append(f"Parameter '{param}' value '{value}' not in allowed values {param_values}")
    
    return {
        "valid": len(errors) == 0,
        "warnings": warnings,
        "errors": errors,
    }


def get_supported_params(model_name: str) -> List[str]:
    """获取模型支持的参数列表"""
    config = MODEL_CAPABILITIES.get(model_name, {})
    return config.get("supported_params", [])


def get_param_defaults(model_name: str) -> Dict[str, Any]:
    """获取模型的默认参数值"""
    config = MODEL_CAPABILITIES.get(model_name, {})
    return config.get("defaults", {})


# ============================================================
# 基础工具函数
# ============================================================

def get_model_id(model_name: str) -> str:
    """获取模型的 Replicate ID"""
    return MODELS.get(model_name, model_name)


def get_model_cost(model_name: str) -> float:
    """获取模型的估算费用（USD）"""
    info = MODEL_CAPABILITIES.get(model_name, {})
    return info.get("cost_usd", 0.05)


def get_model_info(model_name: str) -> Dict[str, Any]:
    """获取模型的完整信息"""
    return MODEL_CAPABILITIES.get(model_name, {})


def list_models() -> Dict[str, Dict[str, Any]]:
    """列出所有模型及其能力"""
    return MODEL_CAPABILITIES


def get_aspect_ratio_size(aspect_ratio: str) -> tuple:
    """根据宽高比获取尺寸"""
    return ASPECT_RATIOS.get(aspect_ratio, (1024, 1024))


# ============================================================
# 智能推荐逻辑
# ============================================================

def get_recommended_model(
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
    # 必须用 nano-banana-pro 的情况
    if needs_4k:
        result = {
            "model": "nano-banana-pro",
            "reason": "4K输出只有nano-banana-pro支持",
            "cost_usd": 0.08
        }
        return _check_budget(result, budget_usd)
    
    if num_images > 8:
        result = {
            "model": "nano-banana-pro",
            "reason": f"融合{num_images}张图需要nano-banana-pro（最多14张）",
            "cost_usd": 0.08
        }
        return _check_budget(result, budget_usd)
    
    # flux-2-pro 适用场景（4-8 张图 + 一致性需求）
    if needs_character_consistency and 4 <= num_images <= 8:
        result = {
            "model": "flux-2-pro",
            "reason": f"角色/产品一致性 + {num_images}张参考图，flux-2-pro性价比更优",
            "cost_usd": 0.045
        }
        return _check_budget(result, budget_usd)
    
    if needs_json_control:
        result = {
            "model": "flux-2-pro",
            "reason": "JSON 结构化精确控制（相机、光照、构图）",
            "cost_usd": 0.045
        }
        return _check_budget(result, budget_usd)
    
    if needs_pro_editing:
        result = {
            "model": "nano-banana-pro",
            "reason": "专业编辑（光照/景深/色彩分级）需要Pro",
            "cost_usd": 0.08
        }
        return _check_budget(result, budget_usd)
    
    if num_images > 3:
        result = {
            "model": "flux-2-pro",
            "reason": f"融合{num_images}张图，flux-2-pro支持最多8张",
            "cost_usd": 0.045
        }
        return _check_budget(result, budget_usd)
    
    # 标准文字或简单编辑
    if needs_text or needs_multi_image:
        result = {
            "model": "nano-banana",
            "reason": "标准编辑/简单文字，性价比最优",
            "cost_usd": 0.02
        }
        return _check_budget(result, budget_usd)
    
    # 最简单的编辑
    result = {
        "model": "nano-banana",
        "reason": "简单编辑，默认推荐",
        "cost_usd": 0.02
    }
    return _check_budget(result, budget_usd)


def _check_budget(recommendation: Dict[str, Any], budget_usd: Optional[float]) -> Dict[str, Any]:
    """检查推荐是否在预算内，如果超出则推荐更便宜的替代"""
    if budget_usd is None:
        return recommendation
    
    if recommendation["cost_usd"] <= budget_usd:
        recommendation["within_budget"] = True
        return recommendation
    
    # 超出预算，寻找替代
    for model_name in COST_RANKING:
        cost = get_model_cost(model_name)
        if cost <= budget_usd:
            return {
                "model": model_name,
                "reason": f"原推荐超出预算${budget_usd}，降级到{model_name}",
                "cost_usd": cost,
                "within_budget": True,
                "original_recommendation": recommendation["model"],
            }
    
    # 没有符合预算的模型
    recommendation["within_budget"] = False
    recommendation["budget_warning"] = f"所有模型都超出预算${budget_usd}"
    return recommendation


def check_budget(model_name: str, budget_usd: Optional[float]) -> Dict[str, Any]:
    """
    检查模型是否在预算内
    
    Returns:
        {
            "within_budget": True/False,
            "model": "xxx",
            "cost_usd": 0.xx,
            "suggestion": {...}  # 如果超预算，提供替代建议
        }
    """
    cost = get_model_cost(model_name)
    
    if budget_usd is None or cost <= budget_usd:
        return {
            "within_budget": True,
            "model": model_name,
            "cost_usd": cost,
        }
    
    # 超出预算，推荐替代
    cheaper_options = [m for m in COST_RANKING if get_model_cost(m) <= budget_usd]
    
    if cheaper_options:
        suggestion = cheaper_options[-1]  # 预算内最好的
        return {
            "within_budget": False,
            "model": model_name,
            "cost_usd": cost,
            "budget_usd": budget_usd,
            "suggestion": {
                "model": suggestion,
                "cost_usd": get_model_cost(suggestion),
                "note": f"Consider using {suggestion} to stay within budget"
            }
        }
    else:
        return {
            "within_budget": False,
            "model": model_name,
            "cost_usd": cost,
            "budget_usd": budget_usd,
            "error": f"No model available within budget ${budget_usd}. Minimum cost is ${get_model_cost(COST_RANKING[0])}"
        }


# ============================================================
# 自动发现模型参数
# ============================================================

def discover_model_params(model_id: str) -> Dict[str, Any]:
    """
    从 Replicate API 自动发现模型支持的参数
    
    Args:
        model_id: Replicate 模型 ID（如 "black-forest-labs/flux-1.1-pro"）
                  或本地模型名称（如 "flux-1.1-pro"）
    
    Returns:
        {
            "model_id": "owner/model",
            "parameters": {
                "param_name": {
                    "type": "string/integer/number/boolean/array",
                    "description": "...",
                    "default": ...,
                    "required": True/False,
                    "enum": [...],  # 如果有枚举值
                    "minimum": ...,  # 如果有范围
                    "maximum": ...,
                }
            },
            "required": ["param1", "param2"],
            "suggested_mapping": {...},  # 建议的标准参数映射
        }
    
    Example:
        >>> discover_model_params("flux-1.1-pro")
        >>> discover_model_params("black-forest-labs/flux-1.1-pro")
    """
    try:
        import replicate
    except ImportError:
        return {"error": "replicate package not installed"}
    
    # 如果是本地名称，转换为完整 ID
    if "/" not in model_id:
        model_id = get_model_id(model_id)
    
    try:
        model = replicate.models.get(model_id)
        
        # 获取最新版本的 schema
        if not model.latest_version:
            return {"error": f"Model {model_id} has no versions"}
        
        schema = model.latest_version.openapi_schema
        
        # 解析 input schema
        input_schema = (
            schema.get("components", {})
            .get("schemas", {})
            .get("Input", {})
        )
        
        properties = input_schema.get("properties", {})
        required = input_schema.get("required", [])
        
        # 整理参数信息
        parameters = {}
        for name, prop in properties.items():
            param_info = {
                "type": prop.get("type", "unknown"),
                "description": prop.get("description", ""),
            }
            
            # 添加可选信息
            if "default" in prop:
                param_info["default"] = prop["default"]
            if "enum" in prop:
                param_info["enum"] = prop["enum"]
            if "minimum" in prop:
                param_info["minimum"] = prop["minimum"]
            if "maximum" in prop:
                param_info["maximum"] = prop["maximum"]
            if "format" in prop:
                param_info["format"] = prop["format"]
            
            param_info["required"] = name in required
            
            parameters[name] = param_info
        
        # 生成建议的标准参数映射
        suggested_mapping = _suggest_param_mapping(parameters)
        
        return {
            "model_id": model_id,
            "parameters": parameters,
            "required": required,
            "suggested_mapping": suggested_mapping,
        }
        
    except Exception as e:
        return {"error": str(e)}


def _suggest_param_mapping(api_params: Dict[str, Any]) -> Dict[str, str]:
    """
    根据 API 参数名自动建议标准参数映射
    
    Returns:
        {标准参数名: API参数名}
    """
    # 常见参数名变体映射
    KNOWN_MAPPINGS = {
        # 标准名: [可能的 API 参数名]
        "image": ["image", "input_image", "init_image", "source_image"],
        "mask": ["mask", "mask_image", "inpaint_mask"],
        "prompt": ["prompt", "text_prompt", "text", "caption"],
        "negative_prompt": ["negative_prompt", "negative", "neg_prompt"],
        "strength": ["strength", "prompt_strength", "image_prompt_strength", "denoise_strength", "denoising_strength"],
        "width": ["width", "w", "output_width"],
        "height": ["height", "h", "output_height"],
        "size": ["size", "resolution", "output_size"],
        "aspect_ratio": ["aspect_ratio", "ratio"],
        "seed": ["seed", "random_seed"],
        "guidance": ["guidance", "guidance_scale", "cfg_scale", "cfg"],
        "steps": ["steps", "num_inference_steps", "inference_steps", "num_steps"],
        "num_outputs": ["num_outputs", "batch_size", "num_images"],
        "output_format": ["output_format", "format", "output_type"],
        "quality": ["quality", "output_quality", "jpeg_quality"],
        "upscale": ["scale", "upscale", "upscale_factor", "zoom"],
        "face_restore": ["face_enhance", "face_restore", "restore_faces"],
    }
    
    mapping = {}
    api_param_names = set(api_params.keys())
    
    for std_name, variants in KNOWN_MAPPINGS.items():
        for variant in variants:
            if variant in api_param_names:
                mapping[std_name] = variant
                break
    
    return mapping


def generate_model_config(model_id: str) -> str:
    """
    自动生成模型配置代码，可直接添加到 MODEL_CAPABILITIES
    
    Args:
        model_id: 模型 ID
    
    Returns:
        Python 代码字符串
    
    Example:
        >>> print(generate_model_config("flux-1.1-pro"))
        # 输出可直接复制到配置中的代码
    """
    result = discover_model_params(model_id)
    
    if "error" in result:
        return f"# Error: {result['error']}"
    
    params = result["parameters"]
    required = result["required"]
    mapping = result["suggested_mapping"]
    
    # 生成配置代码
    lines = [
        f'    "{model_id.split("/")[-1] if "/" in model_id else model_id}": {{',
        f'        "name": "{model_id}",',
        f'        "cost_usd": 0.01,  # TODO: 查询实际价格',
        f'        "speed_seconds": "5-10",  # TODO: 估算',
        f'        "quality_tier": "standard",  # TODO: 评估',
        f'        "best_for": [',
        f'            # TODO: 添加适用场景',
        f'        ],',
        f'        # === 参数映射（自动生成） ===',
        f'        "param_mapping": {{',
    ]
    
    for std_name, api_name in mapping.items():
        lines.append(f'            "{std_name}": "{api_name}",')
    
    lines.append(f'        }},')
    lines.append(f'        "supported_params": {list(mapping.keys())},')
    
    # 生成默认值
    defaults = {}
    for std_name, api_name in mapping.items():
        if api_name in params and "default" in params[api_name]:
            defaults[std_name] = params[api_name]["default"]
    
    lines.append(f'        "defaults": {defaults},')
    lines.append(f'    }},')
    
    # 添加原始参数作为注释参考
    lines.append(f'    # --- 原始 API 参数（参考） ---')
    for name, info in params.items():
        req = " [required]" if info.get("required") else ""
        default = f" = {info.get('default')}" if "default" in info else ""
        lines.append(f'    # {name}: {info["type"]}{default}{req}')
    
    return "\n".join(lines)


def list_model_params(model_name: str) -> None:
    """
    打印模型的参数信息（便于调试）
    
    Args:
        model_name: 模型名称或 ID
    """
    result = discover_model_params(model_name)
    
    if "error" in result:
        print(f"Error: {result['error']}")
        return
    
    print(f"\n=== {result['model_id']} ===\n")
    print("Parameters:")
    
    for name, info in result["parameters"].items():
        req = " *" if info.get("required") else ""
        default = f" (default: {info.get('default')})" if "default" in info else ""
        print(f"  {name}: {info['type']}{default}{req}")
        if info.get("description"):
            print(f"    {info['description'][:80]}")
        if info.get("enum"):
            print(f"    options: {info['enum']}")
    
    print(f"\nSuggested mapping to standard params:")
    for std, api in result["suggested_mapping"].items():
        print(f"  {std} -> {api}")
