#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Path Helper - 统一的路径和命名管理工具

遵循 NAMING_SPEC.md 规范，实现：
- 会话 ID 自动生成
- 输入文件命名
- 工作步骤命名（不覆盖模式）
- 输出文件版本管理
- 路径转换（绝对/相对）

核心原则：所有输出不覆盖，全部新增保留
"""

import random
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple


class PathHelper:
    """统一的路径和命名管理（不覆盖模式）"""
    
    # 输入文件类型
    INPUT_TYPES = ["img", "bg", "fg", "ref", "mask"]
    
    # 工作步骤动作类型
    ACTIONS = [
        "extract",    # 抠图/提取
        "edit",       # 编辑
        "generate",   # 生成
        "compose",    # 合成
        "layout",     # 排版
        "enhance",    # 增强
        "resize",     # 缩放
        "adjust",     # 调整
        "crop",       # 裁剪
        "transform",  # 变换
    ]
    
    # ========== 会话 ID ==========
    
    @staticmethod
    def generate_session_id() -> str:
        """
        生成会话 ID
        
        格式: {YYYYMMDD}_{HHmmss}_{random4}
        示例: 20260208_153042_a7b2
        
        Returns:
            str: 生成的会话 ID
        """
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = ''.join(random.choices('0123456789abcdef', k=4))
        return f"{ts}_{suffix}"
    
    @staticmethod
    def is_valid_session_id(session_id: str) -> bool:
        """
        验证会话 ID 格式是否有效
        
        Args:
            session_id: 待验证的会话 ID
            
        Returns:
            bool: 是否有效
        """
        # 匹配格式: YYYYMMDD_HHMMSS_xxxx 或者自定义 ID
        pattern = r'^(\d{8}_\d{6}_[0-9a-f]{4}|[a-zA-Z0-9_-]+)$'
        return bool(re.match(pattern, session_id))
    
    # ========== 输入文件 ==========
    
    @staticmethod
    def input_filename(input_type: str, index: str, ext: str) -> str:
        """
        生成输入文件名
        
        格式: {type}_{index}.{ext}
        示例: img_a.png, bg_a.jpg
        
        Args:
            input_type: 输入类型 (img, bg, fg, ref, mask)
            index: 索引字母 (a, b, c...)
            ext: 文件扩展名 (不含点号)
            
        Returns:
            str: 文件名
        """
        return f"{input_type}_{index}.{ext}"
    
    @staticmethod
    def get_next_input_index(input_dir: Path, input_type: str) -> str:
        """
        获取下一个输入文件索引
        
        Args:
            input_dir: 输入目录
            input_type: 输入类型
            
        Returns:
            str: 下一个可用的索引字母 (a, b, c...)
        """
        if not input_dir.exists():
            return 'a'
        
        pattern = f"{input_type}_*.png"
        existing = list(input_dir.glob(pattern))
        existing.extend(input_dir.glob(f"{input_type}_*.jpg"))
        existing.extend(input_dir.glob(f"{input_type}_*.jpeg"))
        
        if not existing:
            return 'a'
        
        # 提取最大索引
        max_index = 'a'
        for f in existing:
            parts = f.stem.split('_')
            if len(parts) >= 2:
                idx = parts[1]
                if len(idx) == 1 and idx.isalpha():
                    if idx > max_index:
                        max_index = idx
        
        # 返回下一个字母
        return chr(ord(max_index) + 1)
    
    # ========== 工作步骤 ==========
    
    @staticmethod
    def step_dirname(step_num: int, action: str) -> str:
        """
        生成步骤目录名
        
        格式: step_{NN}_{action}
        示例: step_01_extract, step_02_compose
        
        Args:
            step_num: 步骤编号 (1, 2, 3...)
            action: 动作类型
            
        Returns:
            str: 目录名
        """
        return f"step_{step_num:02d}_{action}"
    
    @staticmethod
    def parse_step_dirname(dirname: str) -> Optional[Tuple[int, str]]:
        """
        解析步骤目录名
        
        Args:
            dirname: 目录名
            
        Returns:
            Tuple[int, str] | None: (步骤编号, 动作类型) 或 None
        """
        match = re.match(r'^step_(\d{2})_(\w+)$', dirname)
        if match:
            return int(match.group(1)), match.group(2)
        return None
    
    @staticmethod
    def step_result_filename(action: str, seq: int) -> str:
        """
        生成步骤结果文件名
        
        格式: {action}_{NNN}.png
        示例: extract_001.png, compose_002.png
        
        Args:
            action: 动作类型
            seq: 执行序号
            
        Returns:
            str: 文件名
        """
        return f"{action}_{seq:03d}.png"
    
    @staticmethod
    def debug_filename(seq: int, description: str, ext: str = "png") -> str:
        """
        生成调试文件名
        
        格式: debug_{NNN}_{description}.{ext}
        示例: debug_001_mask.png
        
        Args:
            seq: 序号
            description: 描述
            ext: 扩展名
            
        Returns:
            str: 文件名
        """
        return f"debug_{seq:03d}_{description}.{ext}"
    
    @staticmethod
    def get_next_seq(step_dir: Path, action: str) -> int:
        """
        获取下一个执行序号（扫描目录内已有文件）
        
        Args:
            step_dir: 步骤目录
            action: 动作类型
            
        Returns:
            int: 下一个可用的序号 (1, 2, 3...)
        """
        if not step_dir.exists():
            return 1
        
        pattern = f"{action}_*.png"
        existing = list(step_dir.glob(pattern))
        
        if not existing:
            return 1
        
        # 提取最大序号
        max_seq = 0
        for f in existing:
            match = re.match(rf'{action}_(\d{{3}})\.png$', f.name)
            if match:
                seq = int(match.group(1))
                max_seq = max(max_seq, seq)
        
        return max_seq + 1
    
    @staticmethod
    def get_next_step_num(work_dir: Path) -> int:
        """
        获取下一个步骤编号
        
        Args:
            work_dir: 工作目录 (work/)
            
        Returns:
            int: 下一个可用的步骤编号
        """
        if not work_dir.exists():
            return 1
        
        max_num = 0
        for d in work_dir.iterdir():
            if d.is_dir():
                parsed = PathHelper.parse_step_dirname(d.name)
                if parsed:
                    max_num = max(max_num, parsed[0])
        
        return max_num + 1
    
    @staticmethod
    def find_step_dir(work_dir: Path, step_num: int) -> Optional[Path]:
        """
        查找指定步骤编号的目录
        
        Args:
            work_dir: 工作目录
            step_num: 步骤编号
            
        Returns:
            Path | None: 步骤目录路径或 None
        """
        if not work_dir.exists():
            return None
        
        prefix = f"step_{step_num:02d}_"
        for d in work_dir.iterdir():
            if d.is_dir() and d.name.startswith(prefix):
                return d
        
        return None
    
    @staticmethod
    def list_step_results(step_dir: Path, action: str) -> List[Tuple[int, Path]]:
        """
        列出步骤目录中的所有结果文件
        
        Args:
            step_dir: 步骤目录
            action: 动作类型
            
        Returns:
            List[Tuple[int, Path]]: [(序号, 路径), ...] 按序号排序
        """
        if not step_dir.exists():
            return []
        
        results = []
        pattern = f"{action}_*.png"
        
        for f in step_dir.glob(pattern):
            match = re.match(rf'{action}_(\d{{3}})\.png$', f.name)
            if match:
                seq = int(match.group(1))
                results.append((seq, f))
        
        return sorted(results, key=lambda x: x[0])
    
    # ========== 输出文件 ==========
    
    @staticmethod
    def output_filename(version: str) -> str:
        """
        生成输出文件名
        
        格式: final_{version}.png
        示例: final_v001.png
        
        Args:
            version: 版本号 (v001, v002...)
            
        Returns:
            str: 文件名
        """
        return f"final_{version}.png"
    
    @staticmethod
    def get_next_output_version(output_dir: Path) -> str:
        """
        获取下一个输出版本号
        
        Args:
            output_dir: 输出目录
            
        Returns:
            str: 下一个版本号 (v001, v002...)
        """
        if not output_dir.exists():
            return "v001"
        
        existing = list(output_dir.glob("final_v*.png"))
        
        if not existing:
            return "v001"
        
        max_v = 0
        for f in existing:
            match = re.match(r'final_v(\d{3})\.png$', f.name)
            if match:
                v = int(match.group(1))
                max_v = max(max_v, v)
        
        return f"v{max_v + 1:03d}"
    
    @staticmethod
    def list_output_versions(output_dir: Path) -> List[Tuple[str, Path]]:
        """
        列出所有输出版本
        
        Args:
            output_dir: 输出目录
            
        Returns:
            List[Tuple[str, Path]]: [(版本号, 路径), ...] 按版本排序
        """
        if not output_dir.exists():
            return []
        
        results = []
        for f in output_dir.glob("final_v*.png"):
            match = re.match(r'final_(v\d{3})\.png$', f.name)
            if match:
                version = match.group(1)
                results.append((version, f))
        
        return sorted(results, key=lambda x: x[0])
    
    # ========== 配置文件 ==========
    
    @staticmethod
    def config_filename(name: str, version: Optional[str] = None) -> str:
        """
        生成配置文件名
        
        Args:
            name: 配置名称 (text_layout, template...)
            version: 版本号 (可选，如 v001)
            
        Returns:
            str: 文件名
        """
        if version:
            return f"{name}_{version}.json"
        return f"{name}.json"
    
    @staticmethod
    def get_next_config_version(config_dir: Path, name: str) -> str:
        """
        获取下一个配置版本号
        
        Args:
            config_dir: 配置目录
            name: 配置名称
            
        Returns:
            str: 下一个版本号
        """
        if not config_dir.exists():
            return "v001"
        
        pattern = f"{name}_v*.json"
        existing = list(config_dir.glob(pattern))
        
        if not existing:
            return "v001"
        
        max_v = 0
        for f in existing:
            match = re.match(rf'{name}_v(\d{{3}})\.json$', f.name)
            if match:
                v = int(match.group(1))
                max_v = max(max_v, v)
        
        return f"v{max_v + 1:03d}"
    
    # ========== 版本快照 ==========
    
    @staticmethod
    def snapshot_dirname(version: str) -> str:
        """
        生成快照目录名
        
        Args:
            version: 版本号 (v001, v002...)
            
        Returns:
            str: 目录名
        """
        return version
    
    @staticmethod
    def get_next_snapshot_version(snapshots_dir: Path) -> str:
        """
        获取下一个快照版本号
        
        Args:
            snapshots_dir: 快照目录
            
        Returns:
            str: 下一个版本号
        """
        if not snapshots_dir.exists():
            return "v001"
        
        max_v = 0
        for d in snapshots_dir.iterdir():
            if d.is_dir():
                match = re.match(r'v(\d{3})$', d.name)
                if match:
                    v = int(match.group(1))
                    max_v = max(max_v, v)
        
        return f"v{max_v + 1:03d}"
    
    # ========== 路径转换 ==========
    
    @staticmethod
    def to_relative(session_dir: Path, abs_path: Path) -> str:
        """
        转换为相对路径（相对于会话目录）
        
        Args:
            session_dir: 会话目录
            abs_path: 绝对路径
            
        Returns:
            str: 相对路径字符串
        """
        try:
            return str(abs_path.relative_to(session_dir))
        except ValueError:
            # 如果不是子路径，返回原路径字符串
            return str(abs_path)
    
    @staticmethod
    def to_absolute(session_dir: Path, rel_path: str) -> Path:
        """
        转换为绝对路径
        
        Args:
            session_dir: 会话目录
            rel_path: 相对路径字符串
            
        Returns:
            Path: 绝对路径
        """
        path = Path(rel_path)
        if path.is_absolute():
            return path
        return session_dir / rel_path
    
    # ========== 会话目录结构 ==========
    
    @staticmethod
    def get_session_dirs(session_dir: Path) -> dict:
        """
        获取会话的标准子目录路径
        
        Args:
            session_dir: 会话根目录
            
        Returns:
            dict: 各子目录的路径
        """
        return {
            "input": session_dir / "input",
            "output": session_dir / "output",
            "work": session_dir / "work",
            "config": session_dir / "config",
            "history": session_dir / "history",
            "snapshots": session_dir / "history" / "snapshots",
        }
    
    @staticmethod
    def create_session_structure(session_dir: Path) -> dict:
        """
        创建会话目录结构
        
        Args:
            session_dir: 会话根目录
            
        Returns:
            dict: 创建的目录路径
        """
        dirs = PathHelper.get_session_dirs(session_dir)
        for path in dirs.values():
            path.mkdir(parents=True, exist_ok=True)
        return dirs


# 便捷函数（向后兼容）
def generate_session_id() -> str:
    """生成会话 ID"""
    return PathHelper.generate_session_id()


def get_next_seq(step_dir: Path, action: str) -> int:
    """获取下一个执行序号"""
    return PathHelper.get_next_seq(step_dir, action)


def get_next_output_version(output_dir: Path) -> str:
    """获取下一个输出版本号"""
    return PathHelper.get_next_output_version(output_dir)
