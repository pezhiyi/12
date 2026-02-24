---
name: skill-creator
description: |
  创建和更新 Skill 的必用工具。
  当用户要求创建新 skill、添加新功能、扩展能力时必须使用。
  触发词：创建skill、新建skill、添加skill、写一个skill。
  Use when creating a new skill or updating an existing skill.
compatibility: Python 3.9+
metadata:
  layer: meta
  version: "1.0"
  author: auto-design
---

# Skill Creator

创建规范化 Skill 的指导工具。

## 核心原则

1. **简洁至上** - Context window 是公共资源，只添加 Agent 真正需要的信息
2. **适度自由** - 根据任务脆弱性匹配具体程度（高/中/低自由度）
3. **渐进披露** - Metadata ~100 tokens → SKILL.md <5k tokens → Resources 按需

## 自由度选择

| 自由度 | 适用场景 | 形式 |
|-------|---------|------|
| 高 | 多种方法有效、依赖上下文 | 文本指令 |
| 中 | 有首选模式、允许变化 | 伪代码/参数化脚本 |
| 低 | 操作脆弱、一致性关键 | 具体脚本、少参数 |

## Skill 创建流程

1. **理解需求** - 收集具体使用示例
2. **规划内容** - 确定 scripts/references/assets
3. **初始化** - 运行 `init_skill.py`
4. **编写实现** - 实现资源文件和 SKILL.md
5. **打包验证** - 运行 `package_skill.py`
6. **迭代优化** - 基于实际使用反馈改进

## 脚本使用

初始化新 skill：

```bash
python .cursor/skills/skill-creator/scripts/init_skill.py \
  --name my-new-skill \
  --layer capability \
  --description "What this skill does"
```

打包验证 skill：

```bash
python .cursor/skills/skill-creator/scripts/package_skill.py \
  --path .cursor/skills/my-new-skill
```

## SKILL.md 模板

```markdown
---
name: skill-name
description: |
  What this skill does.
  When to use it (trigger conditions).
compatibility: Python 3.9+
metadata:
  layer: capability
  version: "1.0"
---

# Skill Name

简短描述。

## 使用场景

- 场景 1
- 场景 2

## 参数

| 参数 | 类型 | 必需 | 说明 |
|-----|------|-----|------|
| param1 | str | 是 | 说明 |

## 执行

\`\`\`bash
python .cursor/skills/skill-name/scripts/main.py --param value
\`\`\`

## Notes

- 注意事项
```

## 脚本标准（强制）

每个 skill 的脚本必须遵循以下标准：

### 1. 必须支持 `--config` 参数

```python
parser.add_argument("--config", help="JSON 配置文件路径（推荐用于中文参数）")
```

**原因**：Windows 命令行传递中文参数会出现编码问题，配置文件是唯一可靠的方式。

### 2. UTF-8 编码声明

文件头必须有：

```python
#!/usr/bin/env python
# -*- coding: utf-8 -*-
```

### 3. Windows 编码设置

```python
import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
```

### 4. JSON 输出模式

支持 `--json` 参数输出结构化结果：

```python
parser.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
```

### 5. 完整脚本模板

```python
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""脚本说明"""

import argparse
import json
import sys
from pathlib import Path

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

def main():
    parser = argparse.ArgumentParser(description="脚本说明")
    
    # 配置文件参数（强制支持）
    parser.add_argument("--config", help="JSON 配置文件路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    
    # 其他参数...
    args = parser.parse_args()
    
    # 从配置文件读取参数（优先）
    if args.config:
        with open(args.config, "r", encoding="utf-8") as f:
            config = json.load(f)
        # 使用 config 中的值
    
    # 执行逻辑...
    
    # 输出结果
    result = {"status": "success", ...}
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
```

---

## 不要包含的文件

- README.md（非必需）
- INSTALLATION_GUIDE.md
- CHANGELOG.md
- 用户文档

Skill 只包含 Agent 执行任务所需的信息。

## 参考

- [工作流设计模式](references/workflows.md)
- [输出格式模式](references/output-patterns.md)
- [脚本执行规范](../../rules/script-execution.mdc)
