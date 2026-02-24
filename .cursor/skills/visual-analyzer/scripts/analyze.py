#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
visual-analyzer Skill 入口脚本

使用 Isaac 0.1 做前置分析（位置/头部/主体）或最终检测（质量验收）。
是否调用、调用几次由 Agent 根据顶层规则判断。
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

# 项目根目录（script 在 .cursor/skills/visual-analyzer/scripts/）
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))


from lib.utils.env_loader import get_replicate_token
from lib.api.image_understanding import IsaacClient
from lib.utils.encoding import get_text_with_b64_fallback


def load_cached_analysis(session_id: str) -> Optional[dict]:
    path = PROJECT_ROOT / "data" / "sessions" / session_id / "process" / "visual_analysis.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_analysis(session_id: str, data: dict) -> None:
    path = PROJECT_ROOT / "data" / "sessions" / session_id / "process" / "visual_analysis.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_checklist_from_session(session_id: str) -> Optional[List[str]]:
    """从模板 variant 与 state 合并检测清单（若有）。"""
    state_path = PROJECT_ROOT / "data" / "sessions" / session_id / "state.json"
    if not state_path.exists():
        return None
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    template_id = state.get("template_id")
    if not template_id:
        return None
    # 尝试加载 variant（单主体用 single.json）
    variant_path = PROJECT_ROOT / "templates" / template_id / "variants" / "single.json"
    if not variant_path.exists():
        return None
    try:
        variant = json.loads(variant_path.read_text(encoding="utf-8"))
        checklist = variant.get("agent_notes", {}).get("quality_checklist")
        if checklist:
            return checklist
    except Exception:
        pass
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Visual analyzer: pre-analysis or final check (Isaac 0.1)")
    parser.add_argument("--image", required=True, help="Path to image")
    parser.add_argument("--session-id", default=None, help="Session ID for cache / template")
    parser.add_argument("--use-cache", action="store_true", help="Use cached analysis if available (pre mode)")
    parser.add_argument("--mode", choices=["pre", "final_check"], default="pre", help="pre = subject info, final_check = quality check")
    parser.add_argument("--checklist", default=None, help="Comma-separated checklist (final_check), e.g. 主体完整,抠图干净")
    parser.add_argument("--checklist-b64", default=None, help="Base64 encoded checklist (for PowerShell Chinese support)")
    args = parser.parse_args()
    
    # Base64 解码 checklist（优先级高于普通 --checklist）
    args.checklist = get_text_with_b64_fallback(args.checklist, args.checklist_b64, "checklist")

    image_path = Path(args.image)
    if not image_path.is_absolute():
        image_path = PROJECT_ROOT / image_path
    if not image_path.exists():
        out = {"status": "error", "error": f"Image not found: {args.image}"}
        print(json.dumps(out, ensure_ascii=False))
        sys.exit(1)

    if args.mode == "pre":
        if args.session_id and args.use_cache:
            cached = load_cached_analysis(args.session_id)
            if cached is not None:
                out = {"status": "success", "source": "cache", **cached}
                print(json.dumps(out, ensure_ascii=False, indent=2))
                return
        client = IsaacClient(api_token=get_replicate_token())
        info = client.get_subject_info(image_path)
        if args.session_id:
            save_analysis(args.session_id, info)
        out = {"status": "success", "source": "isaac", **info}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    # final_check
    checklist = None
    if args.checklist:
        checklist = [x.strip() for x in args.checklist.split(",") if x.strip()]
    elif args.session_id:
        checklist = build_checklist_from_session(args.session_id)
    client = IsaacClient(api_token=get_replicate_token())
    result = client.final_check(image_path, checklist=checklist)
    out = {"status": "success", "mode": "final_check", **result}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
