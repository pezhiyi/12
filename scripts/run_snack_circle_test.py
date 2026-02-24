#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
零食圈圈模板测试 - Agent 工程模式

按 SKILL 规范执行：resolve-template → pipeline-action × 3 → compose → text
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORCHESTRATE = PROJECT_ROOT / ".cursor" / "skills" / "design-orchestrator" / "scripts" / "orchestrate.py"

SESSION_ID = "102"
TEMPLATE_ID = "snack_circle"
# 使用 session 101 的宠物图
INPUT_IMG = PROJECT_ROOT / "data" / "sessions" / "101" / "input" / "pet.png"


def run_cmd(step: str, extra_args: list = None):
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

    # 0. 创建 session 102 并复制输入图
    session_dir = PROJECT_ROOT / "data" / "sessions" / SESSION_ID
    input_dir = session_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    
    if not INPUT_IMG.exists():
        print(f"❌ 输入图不存在: {INPUT_IMG}")
        sys.exit(1)
    
    dst = input_dir / "pet.png"
    shutil.copy(INPUT_IMG, dst)
    
    # 创建 state.json
    state = {
        "schema_version": "2.0",
        "session_id": SESSION_ID,
        "template": TEMPLATE_ID,
        "input": {"files": ["input/pet.png"]},
    }
    (session_dir / "state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ Session {SESSION_ID} 已准备，输入: {dst}")

    # 1. resolve-template（确认模板）
    run_cmd("resolve-template", ["--template-hint", "零食圈圈"])

    # 2. analyze（生成 prompt/model 决策）
    run_cmd("analyze", ["--input", str(dst), "--budget", "0.30"])

    # 3. pipeline-action × 3（按模板 pipeline.steps 顺序）
    for action_id in ["subject_1_step_1", "subject_1_step_2", "subject_1_step_3"]:
        args = ["--action-id", action_id]
        if action_id == "subject_1_step_1":
            args.extend(["--input", str(dst)])
        run_cmd("pipeline-action", args)

    # 4. compose（需 --allow-out-of-pipeline 因模板有 pipeline.steps）
    run_cmd("compose", ["--scale", "0.55", "--anchor", "0.5,0.46", "--allow-out-of-pipeline"])

    # 5. text（text_input.json 需 content 字段）
    text_input = session_dir / "text_input.json"
    text_input.write_text(json.dumps({"content": "love"}, ensure_ascii=False), encoding="utf-8")
    run_cmd("text", ["--allow-out-of-pipeline"])

    print("\n" + "="*60)
    final = session_dir / "output" / "final.png"
    if final.exists():
        print(f"✅ 测试完成！输出: {final}")
    else:
        print("⚠ 部分步骤可能失败，请检查上方输出")


if __name__ == "__main__":
    main()
