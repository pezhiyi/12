"""API 客户端模块

提供 Replicate API 客户端和通用参数映射系统。

新架构（推荐使用）：
Agent 使用前请先阅读对应目录的 README.md 选择合适的 API

1. 背景移除 (lib/api/background_removal/)
   - BiRefNet: 专业级抠图（毛发、透明物体）
   - BackgroundRemover851: 标准抠图（预算优先）

2. 图片编辑 (lib/api/image_editing/)
   - Flux2Pro: 高质量编辑
   - NanoBananaPro: 中文文字 + 4K
   - NanoBanana: 中文文字 + 性价比
   - FluxDev: 通用编辑

旧架构（向后兼容）：
- ReplicateClient: 通用客户端（将逐步废弃）
- BackgroundRemover, ImageEditor: 合并客户端（将逐步废弃）
"""

# 基础类
from .base_client import BaseClient, ApiResult

# ============================================================
# 新架构：分类 API（推荐）
# Agent 先读 README.md 再选择
# ============================================================

# 背景移除
from .background_removal import BiRefNet, BackgroundRemover851

# 图片编辑
from .image_editing import Flux2Pro, NanoBanana, NanoBananaPro, FluxDev

# ============================================================
# 旧架构（向后兼容，逐步废弃）
# ============================================================
from .background_remover import BackgroundRemover
from .image_editor import ImageEditor

# 旧客户端（向后兼容）
from .replicate_client import ReplicateClient

from .models_config import (
    # 配置
    MODELS,
    MODEL_CAPABILITIES,
    ASPECT_RATIOS,
    STANDARD_PARAMS,
    COST_RANKING,
    # 基础工具函数
    get_model_id,
    get_model_cost,
    get_model_info,
    get_aspect_ratio_size,
    list_models,
    # 参数构建函数（核心）
    build_model_input,
    validate_params,
    get_supported_params,
    get_param_defaults,
    # 推荐和预算
    get_recommended_model,
    check_budget,
    # 自动发现
    discover_model_params,
    generate_model_config,
    list_model_params,
)

__all__ = [
    # 基础类
    "BaseClient",
    "ApiResult",
    
    # 新架构：分类 API（推荐）
    # 背景移除
    "BiRefNet",
    "BackgroundRemover851",
    # 图片编辑
    "Flux2Pro",
    "NanoBanana",
    "NanoBananaPro",
    "FluxDev",
    
    # 旧架构（向后兼容）
    "BackgroundRemover",
    "ImageEditor",
    "ReplicateClient",
    
    # 配置
    "MODELS",
    "MODEL_CAPABILITIES",
    "ASPECT_RATIOS",
    "STANDARD_PARAMS",
    "COST_RANKING",
    
    # 基础工具函数
    "get_model_id",
    "get_model_cost",
    "get_model_info",
    "get_aspect_ratio_size",
    "list_models",
    
    # 参数构建函数（核心）
    "build_model_input",
    "validate_params",
    "get_supported_params",
    "get_param_defaults",
    
    # 推荐和预算
    "get_recommended_model",
    "check_budget",
    
    # 自动发现
    "discover_model_params",
    "generate_model_config",
    "list_model_params",
]
