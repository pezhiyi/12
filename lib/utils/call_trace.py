#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调用链追踪模块

用于检测 Agent 是否遵循正确的调用链：
- Agent → Orchestrator → Skill → Model

当 Skill 被直接调用（绕过 Orchestrator）时，输出警告。
"""

import os
import sys

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


# 环境变量名称
ENV_ORCHESTRATOR_CALLER = "ORCHESTRATOR_CALLER"
EXPECTED_CALLER = "design-orchestrator"


def is_called_from_orchestrator() -> bool:
    """
    检查当前脚本是否从编排器调用
    
    Returns:
        True 如果是从编排器调用，False 如果是直接调用
    """
    caller = os.environ.get(ENV_ORCHESTRATOR_CALLER, "")
    return caller == EXPECTED_CALLER


def warn_direct_call(skill_name: str, recommended_command: str = None):
    """
    输出直接调用警告
    
    Args:
        skill_name: Skill 名称（如 'text-layout', 'layer-composition'）
        recommended_command: 推荐的正确命令
    """
    if is_called_from_orchestrator():
        return  # 从编排器调用，不输出警告
    
    # 构建推荐命令
    if not recommended_command:
        step_map = {
            "text-layout": "text",
            "layer-composition": "compose",
            "subject-extraction": "extract",
            "image-generator": "extract"
        }
        step = step_map.get(skill_name, "xxx")
        recommended_command = f"python orchestrate.py --step {step} --session-id <session_id>"
    
    # 输出警告
    print()
    print("=" * 70)
    print(f"  WARNING: 直接调用 Skill 脚本 [{skill_name}]")
    print()
    print("  这可能导致：")
    print("    - 参数不会自动缩放（fontSize、position 等）")
    print("    - 检查点机制失效（无法触发 checkpoint）")
    print("    - 状态文件不更新（state.json 不同步）")
    print("    - 文件命名不规范（不遵循模板 output.naming.pattern）")
    print()
    print("  推荐做法：")
    print(f"    {recommended_command}")
    print()
    print("  如果确实需要直接调用，请确保：")
    print("    1. 手动处理参数缩放")
    print("    2. 手动更新 state.json")
    print("    3. 遵循文件命名规范")
    print("=" * 70)
    print()


def check_and_warn(skill_name: str, recommended_command: str = None) -> bool:
    """
    检查调用来源并在直接调用时输出警告
    
    Args:
        skill_name: Skill 名称
        recommended_command: 推荐的正确命令
        
    Returns:
        True 如果是从编排器调用（正常），False 如果是直接调用（已输出警告）
    """
    if is_called_from_orchestrator():
        return True
    
    warn_direct_call(skill_name, recommended_command)
    return False


def log_call_chain(script_name: str):
    """
    记录调用链信息（用于调试）
    
    Args:
        script_name: 当前脚本名称
    """
    caller = os.environ.get(ENV_ORCHESTRATOR_CALLER, "unknown")
    print(f"[CALL_TRACE] {script_name} called by: {caller}")


# 便捷函数：为特定 Skill 生成检查函数
def create_checker(skill_name: str):
    """
    为特定 Skill 创建调用检查函数
    
    使用方式：
    ```python
    from lib.utils.call_trace import create_checker
    check_caller = create_checker("text-layout")
    
    def main():
        check_caller()  # 在 main() 开头调用
        # ... 其他代码
    ```
    """
    def checker():
        check_and_warn(skill_name)
    return checker
