#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
断点续传管理模块

保存流水线执行进度，支持中断后恢复。

使用示例:
    from lib.utils.checkpoint import CheckpointManager
    
    checkpoint = CheckpointManager(session_dir)
    
    # 恢复或开始新流程
    if checkpoint.can_resume():
        state = checkpoint.load()
        start_step = state["current_step"]
    else:
        start_step = 0
    
    # 执行步骤
    for step in pipeline[start_step:]:
        result = execute_step(step)
        checkpoint.save_step(step, result)
    
    # 完成
    checkpoint.complete()
"""

import sys
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import logging

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class CheckpointManager:
    """
    断点续传管理器
    
    保存流水线执行进度，支持中断后恢复。
    
    Features:
    - 步骤级保存：每完成一步保存进度
    - 中间结果保存：保存每步的输出文件路径
    - 安全恢复：校验检查点完整性
    - 自动清理：完成后可选择保留或清理检查点
    """
    
    def __init__(
        self,
        session_dir: Path,
        checkpoint_name: str = "pipeline_checkpoint",
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化检查点管理器
        
        Args:
            session_dir: 会话目录
            checkpoint_name: 检查点文件名
            logger: 日志记录器
        """
        if isinstance(session_dir, str):
            session_dir = Path(session_dir)
        
        self.session_dir = session_dir
        self.checkpoint_dir = session_dir / "checkpoints"
        self.checkpoint_file = self.checkpoint_dir / f"{checkpoint_name}.json"
        self.logger = logger or logging.getLogger(__name__)
        
        # 确保目录存在
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    def start(
        self,
        pipeline_id: str,
        total_steps: int,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        开始新的流水线执行
        
        Args:
            pipeline_id: 流水线标识
            total_steps: 总步骤数
            metadata: 额外元数据
            
        Returns:
            初始状态
        """
        state = {
            "pipeline_id": pipeline_id,
            "status": "running",
            "total_steps": total_steps,
            "current_step": 0,
            "completed_steps": [],
            "step_results": {},
            "started_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self._save_state(state)
        self.logger.info(f"开始新流水线: {pipeline_id}, 共 {total_steps} 步")
        
        return state
    
    def save_step(
        self,
        step_id: str,
        step_index: int,
        result: Dict[str, Any],
        outputs: Optional[List[str]] = None
    ):
        """
        保存步骤完成状态
        
        Args:
            step_id: 步骤 ID
            step_index: 步骤索引（从 0 开始）
            result: 步骤执行结果
            outputs: 输出文件路径列表
        """
        state = self._load_state()
        if not state:
            raise RuntimeError("No active checkpoint. Call start() first.")
        
        step_record = {
            "step_id": step_id,
            "step_index": step_index,
            "completed_at": datetime.now().isoformat(),
            "result": result,
            "outputs": outputs or []
        }
        
        state["completed_steps"].append(step_id)
        state["step_results"][step_id] = step_record
        state["current_step"] = step_index + 1
        state["updated_at"] = datetime.now().isoformat()
        
        self._save_state(state)
        self.logger.debug(f"保存检查点: step {step_index} ({step_id})")
    
    def can_resume(self) -> bool:
        """
        检查是否可以恢复
        
        Returns:
            True 如果存在有效的未完成检查点
        """
        state = self._load_state()
        if not state:
            return False
        
        # 检查是否未完成
        if state.get("status") == "completed":
            return False
        
        # 检查是否有进度
        if state.get("current_step", 0) == 0:
            return False
        
        # 验证输出文件存在
        if not self._validate_outputs(state):
            self.logger.warning("检查点输出文件缺失，无法恢复")
            return False
        
        return True
    
    def load(self) -> Optional[Dict[str, Any]]:
        """
        加载检查点状态
        
        Returns:
            检查点状态，如果不存在则返回 None
        """
        return self._load_state()
    
    def get_resume_point(self) -> Dict[str, Any]:
        """
        获取恢复点信息
        
        Returns:
            包含恢复信息的字典
        """
        state = self._load_state()
        if not state:
            return {
                "can_resume": False,
                "reason": "No checkpoint found"
            }
        
        if state.get("status") == "completed":
            return {
                "can_resume": False,
                "reason": "Pipeline already completed"
            }
        
        current_step = state.get("current_step", 0)
        total_steps = state.get("total_steps", 0)
        completed_steps = state.get("completed_steps", [])
        
        return {
            "can_resume": self.can_resume(),
            "pipeline_id": state.get("pipeline_id"),
            "current_step": current_step,
            "total_steps": total_steps,
            "completed_steps": completed_steps,
            "progress": f"{current_step}/{total_steps}",
            "started_at": state.get("started_at"),
            "last_updated": state.get("updated_at"),
            "step_results": state.get("step_results", {})
        }
    
    def get_step_result(self, step_id: str) -> Optional[Dict[str, Any]]:
        """
        获取指定步骤的结果
        
        Args:
            step_id: 步骤 ID
            
        Returns:
            步骤结果，如果不存在则返回 None
        """
        state = self._load_state()
        if not state:
            return None
        
        return state.get("step_results", {}).get(step_id)
    
    def complete(self, final_result: Optional[Dict] = None):
        """
        标记流水线完成
        
        Args:
            final_result: 最终结果
        """
        state = self._load_state()
        if not state:
            return
        
        state["status"] = "completed"
        state["completed_at"] = datetime.now().isoformat()
        state["updated_at"] = datetime.now().isoformat()
        
        if final_result:
            state["final_result"] = final_result
        
        self._save_state(state)
        self.logger.info(f"流水线完成: {state.get('pipeline_id')}")
    
    def fail(self, error: str, step_id: Optional[str] = None):
        """
        标记流水线失败
        
        Args:
            error: 错误信息
            step_id: 失败的步骤 ID
        """
        state = self._load_state()
        if not state:
            return
        
        state["status"] = "failed"
        state["failed_at"] = datetime.now().isoformat()
        state["updated_at"] = datetime.now().isoformat()
        state["error"] = error
        
        if step_id:
            state["failed_step"] = step_id
        
        self._save_state(state)
        self.logger.error(f"流水线失败: {error}")
    
    def reset(self):
        """重置检查点（删除当前检查点）"""
        if self.checkpoint_file.exists():
            self.checkpoint_file.unlink()
            self.logger.info("检查点已重置")
    
    def cleanup(self, keep_days: int = 7):
        """
        清理旧的检查点
        
        Args:
            keep_days: 保留天数
        """
        if not self.checkpoint_dir.exists():
            return
        
        cutoff = datetime.now().timestamp() - (keep_days * 24 * 3600)
        
        for f in self.checkpoint_dir.glob("*.json"):
            if f.stat().st_mtime < cutoff:
                f.unlink()
                self.logger.debug(f"清理旧检查点: {f.name}")
    
    def _load_state(self) -> Optional[Dict[str, Any]]:
        """加载状态"""
        if not self.checkpoint_file.exists():
            return None
        
        try:
            return json.loads(self.checkpoint_file.read_text(encoding="utf-8"))
        except Exception as e:
            self.logger.error(f"加载检查点失败: {e}")
            return None
    
    def _save_state(self, state: Dict[str, Any]):
        """保存状态"""
        # 先写入临时文件，再原子性重命名
        temp_file = self.checkpoint_file.with_suffix(".tmp")
        
        temp_file.write_text(
            json.dumps(state, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        
        # 原子性重命名
        shutil.move(str(temp_file), str(self.checkpoint_file))
    
    def _validate_outputs(self, state: Dict[str, Any]) -> bool:
        """验证输出文件是否存在"""
        for step_id, step_result in state.get("step_results", {}).items():
            outputs = step_result.get("outputs", [])
            for output in outputs:
                if not Path(output).exists():
                    self.logger.warning(f"输出文件缺失: {output}")
                    return False
        return True


class PipelineExecutor:
    """
    带断点续传的流水线执行器
    
    自动处理检查点保存和恢复
    """
    
    def __init__(
        self,
        session_dir: Path,
        pipeline_id: str,
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化执行器
        
        Args:
            session_dir: 会话目录
            pipeline_id: 流水线 ID
            logger: 日志记录器
        """
        self.session_dir = Path(session_dir)
        self.pipeline_id = pipeline_id
        self.checkpoint = CheckpointManager(session_dir, pipeline_id, logger)
        self.logger = logger or logging.getLogger(__name__)
    
    def execute(
        self,
        steps: List[Dict[str, Any]],
        step_executor: callable,
        resume: bool = True,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        执行流水线
        
        Args:
            steps: 步骤列表，每个步骤包含 {id, name, config}
            step_executor: 步骤执行函数，签名 (step, context) -> result
            resume: 是否尝试恢复
            metadata: 流水线元数据
            
        Returns:
            执行结果
        """
        total_steps = len(steps)
        start_index = 0
        context = {"step_results": {}}
        
        # 尝试恢复
        if resume and self.checkpoint.can_resume():
            state = self.checkpoint.load()
            start_index = state.get("current_step", 0)
            context["step_results"] = {
                step_id: result.get("result", {})
                for step_id, result in state.get("step_results", {}).items()
            }
            self.logger.info(f"从步骤 {start_index} 恢复执行")
        else:
            # 开始新流程
            self.checkpoint.start(self.pipeline_id, total_steps, metadata)
        
        # 执行步骤
        try:
            for i, step in enumerate(steps[start_index:], start=start_index):
                step_id = step.get("id", f"step_{i}")
                step_name = step.get("name", step_id)
                
                self.logger.info(f"执行步骤 {i+1}/{total_steps}: {step_name}")
                
                # 执行
                result = step_executor(step, context)
                
                # 更新上下文
                context["step_results"][step_id] = result
                
                # 保存检查点
                outputs = result.get("outputs", [])
                self.checkpoint.save_step(step_id, i, result, outputs)
            
            # 完成
            final_result = {
                "status": "success",
                "total_steps": total_steps,
                "step_results": context["step_results"]
            }
            self.checkpoint.complete(final_result)
            
            return final_result
            
        except Exception as e:
            self.checkpoint.fail(str(e))
            raise


# ============================================================
# 命令行接口
# ============================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="检查点管理")
    parser.add_argument("--session-dir", type=str, required=True, help="会话目录")
    parser.add_argument("--action", type=str, choices=["status", "reset", "cleanup"],
                       default="status", help="操作类型")
    parser.add_argument("--pipeline-id", type=str, default="pipeline_checkpoint", help="流水线 ID")
    
    args = parser.parse_args()
    
    checkpoint = CheckpointManager(Path(args.session_dir), args.pipeline_id)
    
    if args.action == "status":
        info = checkpoint.get_resume_point()
        print("检查点状态：")
        print(json.dumps(info, indent=2, ensure_ascii=False))
    
    elif args.action == "reset":
        checkpoint.reset()
        print("检查点已重置")
    
    elif args.action == "cleanup":
        checkpoint.cleanup()
        print("清理完成")
