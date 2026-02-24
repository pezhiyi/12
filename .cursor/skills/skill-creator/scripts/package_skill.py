#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Package Skill - 验证并打包 Skill
"""

import argparse
import json
import re
import sys
from pathlib import Path

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def validate_skill(skill_path: Path) -> dict:
    """验证 Skill 目录结构和内容"""
    
    errors = []
    warnings = []
    
    # 检查目录是否存在
    if not skill_path.exists():
        return {
            "status": "error",
            "error": f"Skill directory not found: {skill_path}"
        }
        
    # 检查 SKILL.md
    skill_md = skill_path / "SKILL.md"
    if not skill_md.exists():
        errors.append("SKILL.md not found (required)")
    else:
        content = skill_md.read_text(encoding="utf-8")
        
        # 检查 frontmatter
        if not content.startswith("---"):
            errors.append("SKILL.md missing frontmatter")
        else:
            # 解析 frontmatter
            match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
            if match:
                frontmatter = match.group(1)
                
                # 检查必需字段
                if "name:" not in frontmatter:
                    errors.append("SKILL.md frontmatter missing 'name' field")
                if "description:" not in frontmatter:
                    errors.append("SKILL.md frontmatter missing 'description' field")
                    
                # 检查名称匹配
                name_match = re.search(r"name:\s*(.+)", frontmatter)
                if name_match:
                    name = name_match.group(1).strip()
                    if name != skill_path.name:
                        warnings.append(f"name '{name}' doesn't match directory '{skill_path.name}'")
                        
        # 检查内容长度
        lines = content.split("\n")
        if len(lines) > 500:
            warnings.append(f"SKILL.md is {len(lines)} lines (recommended < 500)")
            
    # 检查 scripts 目录
    scripts_dir = skill_path / "scripts"
    if scripts_dir.exists():
        scripts = list(scripts_dir.glob("*.py"))
        if not scripts:
            warnings.append("scripts/ directory exists but has no .py files")
        else:
            for script in scripts:
                # 检查脚本是否有 main 函数
                content = script.read_text(encoding="utf-8")
                if "def main(" not in content:
                    warnings.append(f"{script.name} missing main() function")
                if 'if __name__ == "__main__"' not in content:
                    warnings.append(f"{script.name} missing if __name__ guard")
                    
    # 检查不应该存在的文件
    unwanted_files = ["README.md", "CHANGELOG.md", "INSTALLATION.md"]
    for filename in unwanted_files:
        if (skill_path / filename).exists():
            warnings.append(f"{filename} found (should be in SKILL.md or references/)")
            
    # 统计
    stats = {
        "has_skill_md": skill_md.exists(),
        "has_scripts": scripts_dir.exists(),
        "has_references": (skill_path / "references").exists(),
        "has_assets": (skill_path / "assets").exists(),
        "script_count": len(list(scripts_dir.glob("*.py"))) if scripts_dir.exists() else 0,
        "reference_count": len(list((skill_path / "references").glob("*.md"))) if (skill_path / "references").exists() else 0
    }
    
    return {
        "status": "valid" if not errors else "invalid",
        "path": str(skill_path),
        "errors": errors,
        "warnings": warnings,
        "stats": stats
    }


def package_skill(skill_path: Path, output_path: Path = None) -> dict:
    """打包 Skill（创建 zip 文件）"""
    import zipfile
    
    # 先验证
    validation = validate_skill(skill_path)
    if validation["status"] != "valid":
        return {
            "status": "error",
            "error": "Validation failed",
            "validation": validation
        }
        
    # 创建 zip
    if output_path is None:
        output_path = skill_path.parent / f"{skill_path.name}.zip"
        
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in skill_path.rglob("*"):
            if file.is_file():
                arcname = file.relative_to(skill_path.parent)
                zf.write(file, arcname)
                
    return {
        "status": "success",
        "package": str(output_path),
        "validation": validation
    }


def main():
    parser = argparse.ArgumentParser(description="Validate and package Skill")
    parser.add_argument("--path", required=True, help="Path to skill directory")
    parser.add_argument("--action", default="validate",
                       choices=["validate", "package"],
                       help="Action to perform")
    parser.add_argument("--output", help="Output path for package")
    
    args = parser.parse_args()
    
    skill_path = Path(args.path)
    
    if args.action == "validate":
        result = validate_skill(skill_path)
    else:
        output_path = Path(args.output) if args.output else None
        result = package_skill(skill_path, output_path)
        
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    if result["status"] not in ["success", "valid"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
