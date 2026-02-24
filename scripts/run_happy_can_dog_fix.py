#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快乐罐罐 - 金毛犬专用重跑（修复误识别为猫的问题）
使用明确的狗/金毛 prompt 覆盖，确保抠出的是用户的狗
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORCHESTRATE = PROJECT_ROOT / ".cursor" / "skills" / "design-orchestrator" / "scripts" / "orchestrate.py"
SESSION_ID = "happy_can_001"
TEMPLATE_ID = "happy_can_sakura"
INPUT_IMG = PROJECT_ROOT / "data" / "sessions" / "happy_can_001" / "input" / "pet.png"

# 金毛犬专用 prompt（强调是狗不是猫）
DOG_PROMPT = """Remove everything except the golden retriever puppy dog's head and a very small part of the neck. 
CRITICAL: This is a DOG (golden retriever puppy), NOT a cat. 
Preserve the dog's fluffy golden/cream fur, bright dark eyes, happy smiling expression with tongue visible, floppy soft ears - exactly as in the original image.
Remove body, feet, background. The head should be isolated with minimal neck. 
Preserve ALL facial features, texture, coloration, and expression exactly - do not alter the pet.
Make background fully transparent. Output must have transparent background (alpha channel)."""

DOG_PROMPT_B64 = base64.b64encode(DOG_PROMPT.encode("utf-8")).decode("ascii")


def run(step: str, extra: list) -> bool:
    cmd = [sys.executable, str(ORCHESTRATE), "--step", step, "--session-id", SESSION_ID, "--template", TEMPLATE_ID] + extra
    print(f"\n>> {step}: {' '.join(extra)}")
    r = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    return r.returncode == 0


def main():
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    
    print("=== 金毛犬专用重跑（修复猫误识别）===")
    
    # 1. BiRefNet 抠图（不用 prompt，应正确保留狗）
    if not run("pipeline-action", ["--action-id", "subject_1_step_1", "--input", str(INPUT_IMG)]):
        print("❌ Step 1 失败"); sys.exit(1)
    
    # 2. 语义编辑 - 用金毛专用 prompt
    if not run("pipeline-action", ["--action-id", "subject_1_step_2", "--prompt-b64", DOG_PROMPT_B64]):
        print("❌ Step 2 失败"); sys.exit(1)
    
    # 5. 语义编辑 - 同样用金毛 prompt
    if not run("pipeline-action", ["--action-id", "subject_1_step_5", "--prompt-b64", DOG_PROMPT_B64]):
        print("❌ Step 5 失败"); sys.exit(1)
    
    # 合成
    if not run("compose", ["--scale", "0.74", "--anchor", "0.5,0.63", "--allow-out-of-pipeline"]):
        print("❌ Compose 失败"); sys.exit(1)
    
    # 复制到 final
    import shutil
    comp = list((PROJECT_ROOT / "data" / "sessions" / SESSION_ID / "process" / "composition").glob("compose_*.png"))
    if comp:
        dst = PROJECT_ROOT / "data" / "sessions" / SESSION_ID / "output" / "final.png"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(comp[-1], dst)
        print(f"\n✅ 完成！输出: {dst}")
    else:
        print("⚠ 未找到合成图")


if __name__ == "__main__":
    main()
