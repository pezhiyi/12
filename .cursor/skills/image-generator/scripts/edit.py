#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Image Editor - 图生图编辑脚本（主要入口）

使用 Replicate API 编辑图像
大多数设计任务都是编辑现有图片，这是主要的工作流程

配置来源：lib/api/models_config.py（公共配置）
使用通用参数映射系统，自动处理不同模型的参数差异。

遵循 NAMING_SPEC v2.0:
- 使用 --out-dir 时自动生成递增文件名: edit_{NNN}.png
- 每次执行生成新文件，不覆盖已有文件
"""

import argparse
import base64
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

# ============================================================
# 从公共配置导入（使用通用参数系统）
# ============================================================

from lib.api.models_config import (
    MODELS,
    MODEL_CAPABILITIES,
    STANDARD_PARAMS,
    get_model_id,
    get_model_cost,
    get_recommended_model,
    get_supported_params,
    check_budget,
    build_model_input,
    validate_params,
)
from lib.utils.encoding import get_text_with_b64_fallback
from lib.utils.path_helper import PathHelper

# 为了向后兼容，保留 EDIT_MODELS 别名
EDIT_MODELS = MODELS

# ============================================================
# 性价比决策说明（Agent 参考）
# ============================================================
# 
# 【性价比规则】Agent 应按以下优先级选择模型：
# 1. 先评估任务需求（是否需要文字？是否需要4K？是否需要多图融合？）
# 2. 选择能满足需求的最低成本模型
# 3. 只在必要时升级到更贵的模型
#
# 【决策流程】
# - 简单编辑（换背景、调色）→ nano-banana ($0.02)
# - 需要文字但不需要4K → nano-banana ($0.02，文字能力good）
# - 需要精确文字/多语言/4K → nano-banana-pro ($0.08)
# - 多图融合(4-14张) → nano-banana-pro ($0.08)
# - 艺术风格测试 → img2img ($0.005)
#
# 详细配置见：lib/api/models_config.py
# ============================================================


from lib.utils.env_loader import get_replicate_token


def image_to_data_uri(image_path: Path) -> str:
    """将图像转换为 data URI"""
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    
    suffix = image_path.suffix.lower()
    mime_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    mime_type = mime_types.get(suffix, "image/png")
    
    return f"data:{mime_type};base64,{data}"


def run_replicate(model: str, input_data: dict, token: str) -> str:
    """调用 Replicate API"""
    import replicate
    
    os.environ["REPLICATE_API_TOKEN"] = token
    
    output = replicate.run(model, input=input_data)
    
    if output is None:
        return None
        
    if hasattr(output, 'url'):
        return output.url
        
    if isinstance(output, str):
        return output
        
    if isinstance(output, list):
        if len(output) > 0:
            item = output[0]
            if hasattr(item, 'url'):
                return item.url
            return str(item)
        return None
        
    try:
        for item in output:
            if hasattr(item, 'url'):
                return item.url
            return str(item)
    except TypeError:
        pass
        
    return str(output)


def download_image(url: str, output_path: Path) -> bool:
    """下载图像到本地"""
    try:
        urllib.request.urlretrieve(url, output_path)
        return True
    except Exception as e:
        print(f"Warning: Failed to download image: {e}", file=sys.stderr)
        return False


def load_config(config_path: str) -> dict:
    """从配置文件加载预设参数"""
    if not config_path:
        return {}
    
    config_file = Path(config_path)
    if config_file.exists():
        try:
            return json.loads(config_file.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Warning: Failed to load config: {e}", file=sys.stderr)
    return {}


def edit_image(
    input_path: str,
    prompt: str,
    # === 标准参数（自动映射到模型特定参数） ===
    model: str = None,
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
    output_format: str = None,
    quality: int = None,
    out_dir: str = None,
    out_filename: str = None,
    # === 控制参数 ===
    config: str = None,
    budget_usd: float = None,
    extra_params: dict = None,
) -> dict:
    """
    编辑图像（图生图）- 主要工作流程
    
    使用通用参数映射系统，自动处理不同模型的参数差异。
    所有参数都是可选的，由 agent 根据需要传入。
    
    Returns:
        结果字典，包含所有使用的参数（便于 agent 迭代修改）
    """
    # 1. 加载配置预设
    preset = load_config(config)
    
    # 2. 合并参数（命令行 > 配置预设 > 默认值）
    final_model = model or preset.get("model", "nano-banana")
    final_strength = strength if strength is not None else preset.get("strength")
    final_size = size or preset.get("size")
    final_aspect = aspect_ratio or preset.get("aspect_ratio")
    final_width = width or preset.get("width")
    final_height = height or preset.get("height")
    final_seed = seed if seed is not None else preset.get("seed")
    final_negative = negative_prompt or preset.get("negative_prompt")
    final_guidance = guidance if guidance is not None else preset.get("guidance")
    final_steps = steps if steps is not None else preset.get("steps")
    final_format = output_format or preset.get("output_format", "png")
    final_quality = quality if quality is not None else preset.get("quality")
    final_out_dir = out_dir or preset.get("out_dir", "outputs")
    final_extra = extra_params or preset.get("extra_params", {})
    final_budget = budget_usd or preset.get("budget_usd")
    
    # 3. 获取模型费用
    estimated_cost = get_model_cost(final_model)
    
    # 4. 预算检查
    if final_budget:
        budget_result = check_budget(final_model, final_budget)
        if not budget_result["within_budget"]:
            if "suggestion" in budget_result:
                return {
                    "status": "budget_warning",
                    "error": f"Model {final_model} costs ${estimated_cost}, exceeds budget ${final_budget}",
                    "suggestion": budget_result["suggestion"]
                }
            else:
                return {
                    "status": "budget_error",
                    "error": budget_result.get("error", f"No model available within budget ${final_budget}")
                }
    
    # 5. 验证
    token = get_replicate_token()
    if not token:
        return {"status": "error", "error": "REPLICATE_API_TOKEN not found"}
        
    input_file = Path(input_path)
    if not input_file.exists():
        return {"status": "error", "error": f"Input file not found: {input_path}"}
        
    # 6. 获取模型 ID
    model_id = get_model_id(final_model)
    
    # 7. 转换图像
    image_uri = image_to_data_uri(input_file)
    
    # 8. 使用通用函数构建 API 输入参数（自动处理参数映射）
    input_data = build_model_input(
        final_model,
        image=image_uri,
        prompt=prompt,
        strength=final_strength,
        size=final_size,
        aspect_ratio=final_aspect,
        width=final_width,
        height=final_height,
        seed=final_seed,
        negative_prompt=final_negative,
        guidance=final_guidance,
        steps=final_steps,
        output_format=final_format,
    )
    
    # 添加额外参数（直接传递）
    input_data.update(final_extra)
    
    # 参数验证（获取警告）
    validation = validate_params(
        final_model,
        strength=final_strength,
        size=final_size,
        aspect_ratio=final_aspect,
        width=final_width,
        height=final_height,
        seed=final_seed,
        negative_prompt=final_negative,
        guidance=final_guidance,
        steps=final_steps,
    )
    
    # 9. 创建输出目录和文件名（NAMING_SPEC v2.0）
    output_dir = Path(final_out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if out_filename:
        # 使用自定义文件名
        output_filename = out_filename
        seq = None
    else:
        # 使用命名规范：edit_{NNN}.{ext}（不覆盖模式）
        seq = PathHelper.get_next_seq(output_dir, "edit")
        output_filename = f"edit_{seq:03d}.{final_format}"
    
    output_path = output_dir / output_filename
    
    # 10. 调用 API
    try:
        start_time = time.time()
        image_url = run_replicate(model_id, input_data, token)
        duration_ms = int((time.time() - start_time) * 1000)
        
        if not image_url:
            return {"status": "error", "error": "No output from model"}
            
        # 11. 下载图像
        if download_image(image_url, output_path):
            result = {
                "status": "success",
                "output": str(output_path),
                "seq": seq,  # 序号（不覆盖模式，NAMING_SPEC v2.0）
                "url": image_url,
                "duration_ms": duration_ms,
                "cost": {
                    "model": final_model,
                    "estimated_usd": estimated_cost,
                    "budget_usd": final_budget,
                    "within_budget": final_budget is None or estimated_cost <= final_budget,
                },
                "params_used": {
                    "input": str(input_file),
                    "prompt": prompt,
                    "model": final_model,
                    "strength": final_strength,
                    "size": final_size,
                    "aspect_ratio": final_aspect,
                    "width": final_width,
                    "height": final_height,
                    "seed": final_seed,
                    "negative_prompt": final_negative,
                    "guidance": final_guidance,
                    "steps": final_steps,
                    "output_format": final_format,
                    "quality": final_quality,
                },
                "api_input": input_data,
                "cost_optimization": {
                    "current_cost": f"${estimated_cost}",
                    "cheaper_alternative": "nano-banana ($0.02)" if final_model == "nano-banana-pro" else None,
                    "quality_upgrade": "nano-banana-pro ($0.08, 4K+文字)" if final_model != "nano-banana-pro" else None,
                    "tip": "Only use Pro when you need precise text/4K/multi-image fusion",
                },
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


def main():
    parser = argparse.ArgumentParser(
        description="Edit images using Replicate API (Primary workflow)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 基础编辑（使用默认 nano-banana）
  python edit.py --input photo.png --prompt "remove background"
  
  # 使用 Pro 版本进行高质量编辑
  python edit.py --input photo.png --prompt "add text 'Hello'" --model nano-banana-pro
  
  # 使用 SD 模型进行风格迁移
  python edit.py --input photo.png --prompt "oil painting style" --model img2img --strength 0.7
  
  # 从模板配置加载预设
  python edit.py --input photo.png --prompt "edit" --config template_preset.json
  
  # 指定所有参数（完全由 agent 控制）
  python edit.py --input photo.png --prompt "change background" \\
    --model nano-banana --strength 0.7 --size 2K --seed 12345
"""
    )
    
    # 模型信息（优先检查）
    parser.add_argument("--list-models", action="store_true",
                       help="List available models and their capabilities")
    parser.add_argument("--list-params", type=str, metavar="MODEL",
                       help="List supported parameters for a specific model")
    
    # 主要参数（仅编辑时必需）
    parser.add_argument("--input", help="Input image path")
    parser.add_argument("--prompt", help="Edit instructions")
    parser.add_argument("--prompt-b64", help="Base64 encoded prompt (for PowerShell Chinese support)")
    
    # 标准参数（自动映射到模型特定参数）
    parser.add_argument("--model", choices=list(EDIT_MODELS.keys()),
                       help="Model: nano-banana (fast), nano-banana-pro (quality)")
    parser.add_argument("--strength", type=float,
                       help="Edit strength 0-1 (auto-mapped to model-specific param)")
    parser.add_argument("--size", choices=["1K", "2K", "4K"],
                       help="Output resolution (nano-banana-pro only)")
    parser.add_argument("--aspect-ratio",
                       help="Aspect ratio: 1:1, 16:9, 9:16, etc.")
    parser.add_argument("--width", type=int, help="Custom width (some models)")
    parser.add_argument("--height", type=int, help="Custom height (some models)")
    parser.add_argument("--seed", type=int, help="Random seed for reproducibility")
    parser.add_argument("--negative-prompt", help="Negative prompt (SD models)")
    parser.add_argument("--guidance", type=float, help="Guidance scale (SD/FLUX models)")
    parser.add_argument("--steps", type=int, help="Inference steps (SD/FLUX models)")
    
    # 输出参数
    parser.add_argument("--output-format", choices=["png", "jpg", "webp"],
                       help="Output format")
    parser.add_argument("--quality", type=int, help="Output quality 1-100")
    parser.add_argument("--out-dir", help="Output directory")
    parser.add_argument("--out-filename", help="Custom output filename")
    
    # 控制参数
    parser.add_argument("--config", help="Config file with preset parameters (JSON)")
    parser.add_argument("--budget", type=float, 
                       help="Budget limit in USD (warns if model cost exceeds)")
    parser.add_argument("--recommend", action="store_true",
                       help="Get model recommendation based on task needs")
    
    args = parser.parse_args()
    
    # 列出模型信息
    if args.list_models:
        # 只显示关键信息
        summary = {}
        for name, info in MODEL_CAPABILITIES.items():
            summary[name] = {
                "cost_usd": info.get("cost_usd"),
                "supported_params": info.get("supported_params", []),
                "best_for": info.get("best_for", []),
            }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return
    
    # 列出模型支持的参数
    if args.list_params:
        model_name = args.list_params
        params = get_supported_params(model_name)
        if params:
            print(json.dumps({
                "model": model_name,
                "supported_params": params,
                "param_mapping": MODEL_CAPABILITIES.get(model_name, {}).get("param_mapping", {}),
                "defaults": MODEL_CAPABILITIES.get(model_name, {}).get("defaults", {}),
            }, indent=2, ensure_ascii=False))
        else:
            print(f"Model '{model_name}' not found", file=sys.stderr)
            sys.exit(1)
        return
    
    # 获取模型推荐
    if args.recommend:
        recommendation = get_recommended_model(
            needs_text=False,
            needs_4k=False,
        )
        print(json.dumps({
            "recommendation": recommendation,
            "all_models_cost": {m: MODEL_CAPABILITIES[m].get("cost_usd") for m in MODEL_CAPABILITIES if "cost_usd" in MODEL_CAPABILITIES.get(m, {})},
            "tip": "Use --budget to set cost limit"
        }, indent=2, ensure_ascii=False))
        return
    
    # Base64 解码 prompt（优先级高于普通 --prompt）
    prompt = get_text_with_b64_fallback(args.prompt, args.prompt_b64, "prompt")
    
    # 验证必需参数
    if not args.input or not prompt:
        parser.error("--input and --prompt (or --prompt-b64) are required for editing")
    
    result = edit_image(
        input_path=args.input,
        prompt=prompt,
        model=args.model,
        strength=args.strength,
        size=args.size,
        aspect_ratio=args.aspect_ratio,
        width=args.width,
        height=args.height,
        seed=args.seed,
        negative_prompt=args.negative_prompt,
        guidance=args.guidance,
        steps=args.steps,
        output_format=args.output_format,
        quality=args.quality,
        out_dir=args.out_dir,
        out_filename=args.out_filename,
        config=args.config,
        budget_usd=args.budget,
    )
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    if result["status"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
