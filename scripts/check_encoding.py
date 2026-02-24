#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
编码诊断脚本

诊断当前环境的编码配置
"""

import sys
import locale
import os


def diagnose():
    """诊断编码配置"""
    print("=== 编码诊断 ===")
    print(f"Python 版本: {sys.version}")
    print(f"平台: {sys.platform}")
    print(f"默认编码: {sys.getdefaultencoding()}")
    print(f"标准输出编码: {sys.stdout.encoding}")
    print(f"标准输入编码: {sys.stdin.encoding}")
    print(f"文件系统编码: {sys.getfilesystemencoding()}")
    print(f"区域设置: {locale.getpreferredencoding()}")
    print(f"PYTHONIOENCODING: {os.environ.get('PYTHONIOENCODING', '未设置')}")
    print(f"PYTHONUTF8: {os.environ.get('PYTHONUTF8', '未设置')}")
    
    # 测试中文
    test_str = "测试中文：柯基小一点"
    print(f"\n=== 中文测试 ===")
    print(f"测试字符串: {test_str}")
    
    # 诊断结果
    print("\n=== 诊断结果 ===")
    issues = []
    
    if sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        issues.append("标准输出编码不是 UTF-8")
    
    if sys.stdin.encoding.lower() not in ("utf-8", "utf8"):
        issues.append("标准输入编码不是 UTF-8")
    
    if not os.environ.get("PYTHONIOENCODING"):
        issues.append("PYTHONIOENCODING 环境变量未设置")
    
    if issues:
        print("⚠️ 发现以下问题：")
        for issue in issues:
            print(f"   - {issue}")
        print("\n请在 PowerShell Profile 中添加以下配置：")
        print("""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 > $null
        """)
    else:
        print("✓ 编码配置正常，中文指令应该可以正常传递")


if __name__ == "__main__":
    diagnose()
    
    # 如果有命令行参数，打印出来验证
    if len(sys.argv) > 1:
        print(f"\n=== 命令行参数测试 ===")
        for i, arg in enumerate(sys.argv[1:], 1):
            print(f"参数 {i}: {arg}")
