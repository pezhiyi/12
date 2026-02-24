#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快乐罐罐模板 - 定制图片生成（按编排器流程）

使用方式:
  python scripts/run_happy_can.py <输入图片路径>
  
示例:
  python scripts/run_happy_can.py data/sessions/input/pet.png
  python scripts/run_happy_can.py "C:/Users/xxx/Desktop/金毛.jpg"

流程: resolve-template → analyze → pipeline-action (step 1,2,5) → compose
注: step 3,4 为 semantic-edit-generate，当前无实现，已跳过
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORCHESTRATE = PROJECT_ROOT / ".cursor" / "skills" / "design-orchestrator" / "scripts" / "orchestrate.py"

SESSION_ID = "happy_can_001"
TEMPLATE_ID = "happy_can_sakura"
# 快乐罐罐 single 变体参数（来自 variants/single.json 和 references）
COMPOSE_SCALE = 0.74
COMPOSE_ANCHOR = "0.5,0.63"  # 参考 references: target_center 50%, 63%


def run_cmd(step: str, extra_args: list = None) -> bool:
    """执行 orchestrate 命令"""
    cmd = [
        sys.executable,
        str(ORCHESTRATE),
        "--step", step,
        "--session-id", SESSION_ID,
        "--template", TEMPLATE_ID,
    ]
    if extra_args:
        cmd.extend(extra_args)
    print(f"\n{'='*60}")
    print(f"▶ {step}: {' '.join(extra_args or [])}")
    print("="*60)
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT), capture_output=False)
    return result.returncode == 0


def main():
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    # 解析输入图片路径
    if len(sys.argv) < 2:
        print("用法: python run_happy_can.py <输入图片路径>")
        print("示例: python run_happy_can.py 金毛.jpg")
        sys.exit(1)
    
    input_path = Path(sys.argv[1])
    if not input_path.is_absolute():
        input_path = (PROJECT_ROOT / input_path).resolve()
    
    if not input_path.exists():
        print(f"❌ 输入图片不存在: {input_path}")
        sys.exit(1)
    
    # 0. 创建 session 并复制输入图
    session_dir = PROJECT_ROOT / "data" / "sessions" / SESSION_ID
    input_dir = session_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    
    # 复制为 pet.png（编排器默认查找 input 目录下的图片）
    dst = input_dir / "pet.png"
    shutil.copy(input_path, dst)
    
    # 创建 state.json
    state = {
        "schema_version": "2.0",
        "session_id": SESSION_ID,
        "template": TEMPLATE_ID,
        "input": {"files": ["input/pet.png"]},
    }
    (session_dir / "state.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"✅ Session {SESSION_ID} 已准备，输入: {dst}")

    # 1. resolve-template（识别快乐罐罐模板）
    if not run_cmd("resolve-template", ["--template-hint", "快乐罐罐"]):
        print("❌ 模板识别失败")
        sys.exit(1)

    # 2. analyze（生成智能 prompt/model 决策）
    if not run_cmd("analyze", ["--input", str(dst), "--budget", "0.30"]):
        print("⚠ analyze 失败，将使用模板默认配置继续")

    # 3. pipeline-action（仅执行已实现的步骤：1 BiRefNet抠图, 2 语义编辑, 5 语义编辑）
    # step 3, 4 为 semantic-edit-generate，当前无 handler，跳过
    working_steps = ["subject_1_step_1", "subject_1_step_2", "subject_1_step_5"]
    for i, action_id in enumerate(working_steps):
        args = ["--action-id", action_id]
        if i == 0:
            args.extend(["--input", str(dst)])
        if not run_cmd("pipeline-action", args):
            print(f"⚠ {action_id} 失败")
            if action_id == "subject_1_step_1":
                print("❌ 抠图失败，无法继续")
                sys.exit(1)
            # step 2 或 5 失败时，尝试仅用抠图结果继续

    # 4. compose（合成到罐头背景）
    if not run_cmd("compose", [
        "--scale", str(COMPOSE_SCALE),
        "--anchor", COMPOSE_ANCHOR,
        "--allow-out-of-pipeline"
    ]):
        print("❌ 合成失败")
        sys.exit(1)

    # 5. text（快乐罐罐模板 text.enabled=false，跳过）
    # 无文字时，将合成图复制为最终输出
    compose_dir = session_dir / "process" / "composition"
    final_dir = session_dir / "output"
    final_dir.mkdir(parents=True, exist_ok=True)
    final = final_dir / "final.png"
    compose_files = sorted(compose_dir.glob("compose_*.png")) if compose_dir.exists() else []
    if compose_files:
        shutil.copy(compose_files[-1], final)
        print(f"   📄 已复制合成图至 output/final.png")

    print("\n" + "="*60)
    if final.exists():
        print(f"✅ 快乐罐罐定制图生成完成！")
        print(f"   输出: {final}")
    else:
        print("⚠ 部分步骤可能失败，请检查上方输出")


if __name__ == "__main__":
    main()
