#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Image Generator - 文本生图脚本

使用 Replicate API 生成图像
注意：大多数设计任务使用 edit.py（图生图），此脚本用于从零生成

配置来源：lib/api/models_config.py（公共配置）
使用通用参数映射系统，自动处理不同模型的参数差异。
"""

import argparse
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
    ASPECT_RATIOS,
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

# ============================================================
# 性价比决策说明（Agent 参考）
# ============================================================
#
# 【性价比规则】生成图片时：
# 1. 快速预览/测试 → flux-schnell ($0.003) 最便宜
# 2. 高质量艺术图（无文字）→ flux-1.1-pro ($0.04)
# 3. 需要文字 → nano-banana ($0.02) 或 nano-banana-pro ($0.08)
# 4. 需要 4K 或精确文字 → nano-banana-pro ($0.08)
#
# 详细配置见：lib/api/models_config.py
# ============================================================


from lib.utils.env_loader import get_replicate_token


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


def generate_image(
    prompt: str,
    # === 标准参数（自动映射到模型特定参数） ===
    model: str = None,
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
    生成图像（文本生图）
    
    使用通用参数映射系统，自动处理不同模型的参数差异。
    所有参数都是可选的，由 agent 根据需要传入。
    
    Returns:
        结果字典，包含所有使用的参数和费用信息
    """
    # 1. 加载配置预设
    preset = load_config(config)
    
    # 2. 合并参数
    final_model = model or preset.get("model", "flux-1.1-pro")
    final_aspect = aspect_ratio or preset.get("aspect_ratio", "1:1")
    final_width = width or preset.get("width")
    final_height = height or preset.get("height")
    final_size = size or preset.get("size")
    final_seed = seed if seed is not None else preset.get("seed")
    final_negative = negative_prompt or preset.get("negative_prompt")
    final_guidance = guidance if guidance is not None else preset.get("guidance")
    final_steps = steps if steps is not None else preset.get("steps")
    final_num_outputs = num_outputs if num_outputs is not None else preset.get("num_outputs")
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
        
    # 6. 获取模型 ID
    model_id = get_model_id(final_model)
    
    # 7. 计算尺寸（如果需要）
    if final_width and final_height:
        w, h = final_width, final_height
    elif final_aspect in ASPECT_RATIOS:
        w, h = ASPECT_RATIOS[final_aspect]
    else:
        w, h = 1024, 1024
        
    # 8. 使用通用函数构建 API 输入参数
    input_data = build_model_input(
        final_model,
        prompt=prompt,
        aspect_ratio=final_aspect,
        width=final_width,  # 只传明确指定的
        height=final_height,
        size=final_size,
        seed=final_seed,
        negative_prompt=final_negative,
        guidance=final_guidance,
        steps=final_steps,
        num_outputs=final_num_outputs,
        output_format=final_format,
    )
    
    # 添加额外参数
    input_data.update(final_extra)
    
    # 参数验证
    validation = validate_params(
        final_model,
        aspect_ratio=final_aspect,
        width=final_width,
        height=final_height,
        size=final_size,
        seed=final_seed,
        negative_prompt=final_negative,
        guidance=final_guidance,
        steps=final_steps,
        num_outputs=final_num_outputs,
    )
        
    # 9. 创建输出目录和文件名
    output_dir = Path(final_out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if out_filename:
        output_filename = out_filename
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"gen_{timestamp}.{final_format}"
    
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
                "url": image_url,
                "duration_ms": duration_ms,
                "cost": {
                    "model": final_model,
                    "estimated_usd": estimated_cost,
                    "budget_usd": final_budget,
                    "within_budget": final_budget is None or estimated_cost <= final_budget,
                },
                "params_used": {
                    "prompt": prompt,
                    "model": final_model,
                    "aspect_ratio": final_aspect,
                    "width": w,
                    "height": h,
                    "size": final_size,
                    "seed": final_seed,
                    "negative_prompt": final_negative,
                    "guidance": final_guidance,
                    "steps": final_steps,
                    "num_outputs": final_num_outputs,
                    "output_format": final_format,
                },
                "api_input": input_data,
                "cost_optimization": {
                    "current_cost": f"${estimated_cost}",
                    "cheapest_option": "flux-schnell ($0.003)",
                    "best_quality": "nano-banana-pro ($0.08, 4K+文字)",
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
        description="Generate images using Replicate API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Note: For editing existing images, use edit.py instead (primary workflow).

Examples:
  # 基础生成（快速预览）
  python generate.py --prompt "a cute corgi" --model flux-schnell
  
  # 指定模型和比例
  python generate.py --prompt "portrait" --model flux-1.1-pro --aspect-ratio 3:4
  
  # 高质量带文字
  python generate.py --prompt "poster with text 'Hello'" --model nano-banana-pro --size 4K
  
  # SD 模型带负向提示词
  python generate.py --prompt "beautiful landscape" --model sdxl \\
    --negative-prompt "blurry, low quality" --guidance 7.5 --steps 30
  
  # 从配置文件加载预设
  python generate.py --prompt "design" --config template_preset.json
"""
    )
    
    # 模型信息
    parser.add_argument("--list-models", action="store_true",
                       help="List available models and capabilities")
    parser.add_argument("--list-params", type=str, metavar="MODEL",
                       help="List supported parameters for a specific model")
    
    # 主要参数
    parser.add_argument("--prompt", help="Image description")
    parser.add_argument("--prompt-b64", help="Base64 encoded prompt (for PowerShell Chinese support)")
    
    # 标准参数（自动映射）
    parser.add_argument("--model", choices=list(MODELS.keys()),
                       help="Model to use")
    parser.add_argument("--aspect-ratio", choices=list(ASPECT_RATIOS.keys()),
                       help="Aspect ratio")
    parser.add_argument("--width", type=int, help="Custom width")
    parser.add_argument("--height", type=int, help="Custom height")
    parser.add_argument("--size", choices=["1K", "2K", "4K"],
                       help="Output resolution (nano-banana-pro only)")
    parser.add_argument("--seed", type=int, help="Random seed")
    parser.add_argument("--negative-prompt", help="Negative prompt (SD models)")
    parser.add_argument("--guidance", type=float, help="Guidance scale (SD/FLUX models)")
    parser.add_argument("--steps", type=int, help="Inference steps (SD/FLUX models)")
    parser.add_argument("--num-outputs", type=int, help="Number of images to generate")
    
    # 输出参数
    parser.add_argument("--output-format", choices=["png", "jpg", "webp"],
                       help="Output format")
    parser.add_argument("--quality", type=int, help="Output quality 1-100")
    parser.add_argument("--out-dir", help="Output directory")
    parser.add_argument("--out-filename", help="Custom output filename")
    
    # 控制参数
    parser.add_argument("--config", help="Config file with preset parameters")
    parser.add_argument("--budget", type=float,
                       help="Budget limit in USD (warns if model cost exceeds)")
    
    args = parser.parse_args()
    
    # 列出模型信息
    if args.list_models:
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
        info = MODEL_CAPABILITIES.get(model_name, {})
        if info:
            print(json.dumps({
                "model": model_name,
                "supported_params": info.get("supported_params", []),
                "param_mapping": info.get("param_mapping", {}),
                "defaults": info.get("defaults", {}),
            }, indent=2, ensure_ascii=False))
        else:
            print(f"Model '{model_name}' not found", file=sys.stderr)
            sys.exit(1)
        return
    
    # Base64 解码 prompt（优先级高于普通 --prompt）
    prompt = get_text_with_b64_fallback(args.prompt, args.prompt_b64, "prompt")
    
    # 验证必需参数
    if not prompt:
        parser.error("--prompt (or --prompt-b64) is required for generation")
    
    result = generate_image(
        prompt=prompt,
        model=args.model,
        aspect_ratio=args.aspect_ratio,
        width=args.width,
        height=args.height,
        size=args.size,
        seed=args.seed,
        negative_prompt=args.negative_prompt,
        guidance=args.guidance,
        steps=args.steps,
        num_outputs=args.num_outputs,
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
