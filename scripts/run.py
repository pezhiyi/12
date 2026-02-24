#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Auto Design CLI - 命令行入口

提供统一的命令行接口
"""

import argparse
import sys
from pathlib import Path

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def cmd_design(args):
    """执行设计任务 - 已废弃，请使用分步执行"""
    print("=" * 70)
    print("  错误: run.py design 命令已废弃")
    print("=" * 70)
    print()
    print("设计任务必须分步执行，请直接调用 orchestrate.py：")
    print()
    print("正确的执行流程：")
    print("  1. Agent 查看输入图和参考图")
    print("  2. python .cursor/skills/design-orchestrator/scripts/orchestrate.py \\")
    print(f"       --session-id {args.session} --template {args.template} --step prepare")
    print("  3. python ... --step extraction --input <图片路径>")
    print("  4. Agent 查看抠图结果，决定 scale/anchor 参数")
    print("  5. python ... --step composition --params '{\"scale\": X, \"anchor\": [X,Y]}'")
    print("  6. Agent 查看合成结果，对比参考图")
    print("  7. python ... --step text --text-b64 <Base64编码文字>")
    print("  8. Agent 最终检查")
    print()
    print("详细说明请阅读: .cursor/skills/design-orchestrator/SKILL.md")
    sys.exit(1)


def cmd_session(args):
    """管理会话"""
    sys.path.insert(0, str(PROJECT_ROOT / ".cursor" / "skills" / "session-manager" / "scripts"))
    from manager import SessionManager
    import json
    
    manager = SessionManager()
    
    if args.action == "create":
        result = manager.create_session(args.session, args.template, args.input or [])
    elif args.action == "status":
        result = manager.get_status(args.session)
    elif args.action == "list":
        result = {"sessions": manager.list_sessions()}
    else:
        result = {"error": f"Unknown action: {args.action}"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_template(args):
    """管理模板"""
    sys.path.insert(0, str(PROJECT_ROOT / ".cursor" / "skills" / "template-loader" / "scripts"))
    from loader import TemplateLoader
    import json
    
    loader = TemplateLoader()
    
    if args.action == "list":
        result = {"templates": loader.list_templates()}
    elif args.action == "validate":
        result = loader.validate(args.template)
    elif args.action == "load":
        result = loader.load(args.template)
    else:
        result = {"error": f"Unknown action: {args.action}"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_skill(args):
    """管理 Skills"""
    sys.path.insert(0, str(PROJECT_ROOT / ".cursor" / "skills" / "skill-creator" / "scripts"))
    import json
    
    if args.action == "create":
        from init_skill import init_skill
        result = init_skill(
            args.name,
            args.layer,
            args.description,
            Path(".cursor/skills")
        )
    elif args.action == "validate":
        from package_skill import validate_skill
        result = validate_skill(Path(args.path))
    elif args.action == "list":
        skills_dir = PROJECT_ROOT / ".cursor" / "skills"
        skills = []
        for skill_dir in skills_dir.iterdir():
            if skill_dir.is_dir():
                skill_md = skill_dir / "SKILL.md"
                if skill_md.exists():
                    skills.append({
                        "name": skill_dir.name,
                        "path": str(skill_dir)
                    })
        result = {"skills": skills}
    else:
        result = {"error": f"Unknown action: {args.action}"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(
        description="Auto Design System CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 创建新设计
  python scripts/run.py design --session 001 --template template01 --input pet_a.png pet_b.png
  
  # 调整设计
  python scripts/run.py design --session 001 --instruction "柯基小一点" --incremental
  
  # 列出会话
  python scripts/run.py session list
  
  # 列出模板
  python scripts/run.py template list
  
  # 创建新 Skill
  python scripts/run.py skill create --name my-skill --layer capability
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # design 命令
    design_parser = subparsers.add_parser("design", help="Execute design task")
    design_parser.add_argument("--session", "-s", required=True, help="Session ID")
    design_parser.add_argument("--template", "-t", default="template01", help="Template ID")
    design_parser.add_argument("--input", "-i", nargs="*", help="Input files")
    design_parser.add_argument("--instruction", help="Adjustment instruction")
    design_parser.add_argument("--incremental", action="store_true", help="Incremental update")
    design_parser.add_argument("--validate-only", action="store_true", help="Only validate")
    design_parser.set_defaults(func=cmd_design)
    
    # session 命令
    session_parser = subparsers.add_parser("session", help="Manage sessions")
    session_parser.add_argument("action", choices=["create", "status", "list"], help="Action")
    session_parser.add_argument("--session", "-s", help="Session ID")
    session_parser.add_argument("--template", "-t", default="template01", help="Template ID")
    session_parser.add_argument("--input", "-i", nargs="*", help="Input files")
    session_parser.set_defaults(func=cmd_session)
    
    # template 命令
    template_parser = subparsers.add_parser("template", help="Manage templates")
    template_parser.add_argument("action", choices=["list", "validate", "load"], help="Action")
    template_parser.add_argument("--template", "-t", help="Template ID")
    template_parser.set_defaults(func=cmd_template)
    
    # skill 命令
    skill_parser = subparsers.add_parser("skill", help="Manage skills")
    skill_parser.add_argument("action", choices=["create", "validate", "list"], help="Action")
    skill_parser.add_argument("--name", help="Skill name")
    skill_parser.add_argument("--layer", default="capability", help="Skill layer")
    skill_parser.add_argument("--description", default="Skill description", help="Description")
    skill_parser.add_argument("--path", help="Skill path (for validate)")
    skill_parser.set_defaults(func=cmd_skill)
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
        
    args.func(args)


if __name__ == "__main__":
    main()
