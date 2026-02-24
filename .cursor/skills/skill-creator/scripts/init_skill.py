#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Init Skill - 初始化新 Skill 目录结构
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


SKILL_MD_TEMPLATE = '''---
name: {name}
description: |
  {description}
compatibility: Python 3.9+
metadata:
  layer: {layer}
  version: "1.0"
  author: auto-design
  created: "{created}"
---

# {title}

{description}

## 使用场景

- 场景 1
- 场景 2

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| input | str | 是 | 输入文件路径 |
| output | str | 否 | 输出文件路径 |

## 执行

```bash
python .cursor/skills/{name}/scripts/main.py \\
  --input input.png \\
  --output output.png
```

## Notes

- 待补充
'''

MAIN_PY_TEMPLATE = '''#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
{title} - 主脚本

{description}
"""

import argparse
import json
import sys
from pathlib import Path

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.logger import get_logger

logger = get_logger(__name__)


def main():
    parser = argparse.ArgumentParser(description="{title}")
    parser.add_argument("--input", required=True, help="Input file")
    parser.add_argument("--output", help="Output file")
    
    args = parser.parse_args()
    
    logger.info(f"Processing: {{args.input}}")
    
    # TODO: 实现主逻辑
    
    result = {{
        "status": "success",
        "input": args.input,
        "output": args.output or "default_output.png"
    }}
    
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
'''


def init_skill(
    name: str,
    layer: str = "capability",
    description: str = "Skill description",
    base_path: Path = None
):
    """初始化新 Skill"""
    
    if base_path is None:
        base_path = Path(".cursor/skills")
        
    skill_dir = base_path / name
    
    if skill_dir.exists():
        return {
            "status": "error",
            "error": f"Skill directory already exists: {skill_dir}"
        }
        
    # 创建目录结构
    (skill_dir / "scripts").mkdir(parents=True)
    (skill_dir / "references").mkdir()
    
    # 生成 SKILL.md
    title = name.replace("-", " ").title()
    created = datetime.now().strftime("%Y-%m-%d")
    
    skill_md = SKILL_MD_TEMPLATE.format(
        name=name,
        title=title,
        description=description,
        layer=layer,
        created=created
    )
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    
    # 生成 main.py
    main_py = MAIN_PY_TEMPLATE.format(
        title=title,
        description=description
    )
    (skill_dir / "scripts" / "main.py").write_text(main_py, encoding="utf-8")
    
    return {
        "status": "success",
        "skill_name": name,
        "path": str(skill_dir),
        "files_created": [
            "SKILL.md",
            "scripts/main.py",
            "references/ (empty)"
        ]
    }


def main():
    parser = argparse.ArgumentParser(description="Initialize new Skill")
    parser.add_argument("--name", required=True, help="Skill name (kebab-case)")
    parser.add_argument("--layer", default="capability",
                       choices=["entry", "capability", "foundation", "meta"],
                       help="Skill layer")
    parser.add_argument("--description", default="Skill description",
                       help="Brief description")
    parser.add_argument("--path", help="Base path for skills directory")
    
    args = parser.parse_args()
    
    # 验证名称格式
    if not args.name.replace("-", "").isalnum():
        print(json.dumps({
            "status": "error",
            "error": "Skill name must be kebab-case (lowercase letters, numbers, hyphens)"
        }))
        sys.exit(1)
        
    base_path = Path(args.path) if args.path else None
    result = init_skill(args.name, args.layer, args.description, base_path)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    if result["status"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
