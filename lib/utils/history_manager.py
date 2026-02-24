#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
History Manager - 会话历史管理模块

【系统级强制】
- 每次用户操作结束后必须调用 commit
- 无论成功或失败都要记录版本
- 禁止任何流程在未调用该模块的情况下 return

功能：
- 版本管理（commit/rollback）
- 操作日志记录
- API 调用记录
- 历史查询
"""

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


class HistoryManager:
    """
    会话历史管理器
    
    【强制调用】每次操作结束后必须调用 commit()
    
    使用示例:
    
        history = HistoryManager(session_id)
        
        # 记录操作步骤（可选）
        history.log_operation("extraction", "run_birefnet", duration_ms=2500)
        history.log_api("replicate", "birefnet", duration_ms=2500, cost=0.002)
        
        try:
            result = run_pipeline(...)
            
            # 【强制】提交成功版本
            history.commit(
                instruction="柯基大一点",
                status="success",
                output_path="output/final.png",
                changes={"subject_a.scale": {"from": 0.30, "to": 0.35}}
            )
        except Exception as e:
            # 【强制】提交失败版本
            history.commit(
                instruction="柯基大一点",
                status="failed",
                error=str(e)
            )
            raise
    """
    
    def __init__(self, session_id: str, sessions_dir: Path = None):
        """
        初始化历史管理器
        
        Args:
            session_id: 会话ID
            sessions_dir: 会话根目录
        """
        project_root = Path(__file__).resolve().parents[2]
        
        self.session_id = session_id
        self.sessions_dir = sessions_dir or project_root / "data" / "sessions"
        self.session_dir = self.sessions_dir / session_id
        self.history_dir = self.session_dir / "history"
        self.snapshots_dir = self.history_dir / "snapshots"
        
        # 日志文件
        self.versions_file = self.history_dir / "versions.jsonl"
        self.operations_file = self.history_dir / "operations.jsonl"
        self.api_calls_file = self.history_dir / "api_calls.jsonl"
        
        # 确保目录存在
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        
        # 版本计数器
        self._version_count = self._count_versions()
        # 待提交的操作记录
        self._pending_operations = []
        
    def _count_versions(self) -> int:
        """统计已有版本数量"""
        if not self.versions_file.exists():
            return 0
        count = 0
        try:
            with open(self.versions_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        count += 1
        except Exception:
            pass
        return count
        
    def _write_jsonl(self, filepath: Path, data: Dict):
        """追加写入 JSONL 文件"""
        try:
            with open(filepath, "a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"Warning: Failed to write: {e}", file=sys.stderr)
            
    def _read_jsonl(self, filepath: Path) -> List[Dict]:
        """读取 JSONL 文件"""
        if not filepath.exists():
            return []
        entries = []
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        entries.append(json.loads(line))
        except Exception:
            pass
        return entries
        
    def _get_next_version_id(self) -> str:
        """获取下一个版本号"""
        self._version_count += 1
        return f"v{self._version_count:03d}"
        
    def _create_snapshot(self, version_id: str, output_path: str = None) -> str:
        """创建版本快照"""
        snapshot_dir = self.snapshots_dir / version_id
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        
        # 复制当前 state.json
        state_file = self.session_dir / "state.json"
        if state_file.exists():
            shutil.copy(state_file, snapshot_dir / "state.json")
            
        # 复制输出文件
        if output_path:
            output_file = Path(output_path)
            if not output_file.is_absolute():
                output_file = self.session_dir / output_path
            if output_file.exists():
                shutil.copy(output_file, snapshot_dir / output_file.name)
                
        return str(snapshot_dir.relative_to(self.session_dir))
        
    def log_operation(
        self,
        step: str,
        action: str,
        params: Dict = None,
        duration_ms: int = None,
        status: str = "success",
        output: str = None,
        error: str = None
    ):
        """
        记录操作步骤（可选）
        
        这些记录会在下次 commit 时关联到版本
        """
        ts = datetime.now()
        
        entry = {
            "ts": ts.isoformat(),
            "step": step,
            "action": action,
            "params": params or {},
            "duration_ms": duration_ms,
            "status": status,
            "output": output,
            "error": error
        }
        
        self._write_jsonl(self.operations_file, entry)
        
        # 添加到待提交列表
        self._pending_operations.append({
            "step": step,
            "action": action,
            "duration_ms": duration_ms,
            "status": status
        })
        
    def log_api(
        self,
        api: str,
        model: str,
        input_data: Dict = None,
        output: str = None,
        duration_ms: int = None,
        status: str = "success",
        error: str = None,
        cost: float = None
    ):
        """记录 API 调用（可选）"""
        ts = datetime.now()
        
        entry = {
            "ts": ts.isoformat(),
            "api": api,
            "model": model,
            "input": input_data or {},
            "output": output,
            "duration_ms": duration_ms,
            "status": status,
            "error": error,
            "cost": cost
        }
        
        self._write_jsonl(self.api_calls_file, entry)
        
    def commit(
        self,
        instruction: str,
        status: str,
        parsed_intent: Dict = None,
        output_path: str = None,
        error: str = None,
        changes: Dict = None,
        steps: List[str] = None,
        duration_ms: int = None
    ) -> str:
        """
        提交版本【强制调用】
        
        每次操作结束后必须调用此方法。
        
        Args:
            instruction: 用户指令原文
            status: 执行状态 ("success" 或 "failed")
            parsed_intent: 解析后的意图
            output_path: 输出文件路径
            error: 错误信息
            changes: 变更内容
            steps: 执行的步骤
            duration_ms: 总执行时长
            
        Returns:
            版本ID (如 "v001")
        """
        version_id = self._get_next_version_id()
        ts = datetime.now()
        
        # 创建快照
        snapshot_path = self._create_snapshot(
            version_id,
            output_path if status == "success" else None
        )
        
        # 收集待提交的操作
        operations = self._pending_operations.copy()
        self._pending_operations.clear()
        
        # 构建版本记录
        version_record = {
            "version_id": version_id,
            "ts": ts.isoformat(),
            "instruction": {
                "raw_text": instruction,
                "parsed_intent": parsed_intent or {}
            },
            "operations": operations,
            "result": {
                "status": status,
                "output_path": output_path,
                "snapshot_path": snapshot_path,
                "error": error
            },
            "changes": changes or {},
            "duration_ms": duration_ms
        }
        
        self._write_jsonl(self.versions_file, version_record)
        self._update_current_version(version_id)
        
        return version_id
        
    def _update_current_version(self, version_id: str):
        """更新当前版本指针"""
        state_file = self.session_dir / "state.json"
        if state_file.exists():
            try:
                state = json.loads(state_file.read_text(encoding="utf-8"))
                state["current_version"] = version_id
                state["updated_at"] = datetime.now().isoformat()
                state_file.write_text(
                    json.dumps(state, indent=2, ensure_ascii=False),
                    encoding="utf-8"
                )
            except Exception:
                pass
                
    def get_current_version(self) -> Optional[str]:
        """获取当前版本号"""
        versions = self._read_jsonl(self.versions_file)
        if versions:
            return versions[-1]["version_id"]
        return None
        
    def get_version(self, version_id: str) -> Optional[Dict]:
        """获取指定版本详情"""
        versions = self._read_jsonl(self.versions_file)
        for v in versions:
            if v["version_id"] == version_id:
                return v
        return None
        
    def list_versions(self, limit: int = None) -> List[Dict]:
        """列出版本历史"""
        versions = self._read_jsonl(self.versions_file)
        if limit:
            versions = versions[-limit:]
        return versions
        
    def get_summary(self) -> Dict[str, Any]:
        """获取历史摘要"""
        versions = self._read_jsonl(self.versions_file)
        operations = self._read_jsonl(self.operations_file)
        api_calls = self._read_jsonl(self.api_calls_file)
        
        v_success = sum(1 for v in versions if v.get("result", {}).get("status") == "success")
        v_failed = len(versions) - v_success
        
        total_cost = sum(a.get("cost", 0) or 0 for a in api_calls)
        
        return {
            "session_id": self.session_id,
            "versions": {"total": len(versions), "success": v_success, "failed": v_failed},
            "operations": {"total": len(operations)},
            "api_calls": {"total": len(api_calls), "total_cost": total_cost},
            "current_version": versions[-1]["version_id"] if versions else None
        }
        
    def rollback(self, target_version: str) -> str:
        """
        回滚到指定版本
        
        Args:
            target_version: 目标版本号
            
        Returns:
            新创建的版本号
        """
        target = self.get_version(target_version)
        if not target:
            raise ValueError(f"Version {target_version} not found")
            
        snapshot_dir = self.session_dir / target["result"]["snapshot_path"]
        
        # 恢复 state.json
        snapshot_state = snapshot_dir / "state.json"
        if snapshot_state.exists():
            shutil.copy(snapshot_state, self.session_dir / "state.json")
            
        # 恢复输出文件
        for file in snapshot_dir.iterdir():
            if file.suffix in [".png", ".jpg", ".jpeg"]:
                output_dir = self.session_dir / "output"
                output_dir.mkdir(exist_ok=True)
                shutil.copy(file, output_dir / "final.png")
                break
                
        return self.commit(
            instruction=f"[ROLLBACK] 回滚到 {target_version}",
            status="success",
            parsed_intent={"action": "rollback", "target": target_version},
            output_path=target["result"].get("output_path"),
            changes={"rollback_to": target_version}
        )
        
    @property
    def version_count(self) -> int:
        """获取版本总数"""
        return self._version_count


def get_history_manager(session_id: str) -> HistoryManager:
    """获取历史管理器"""
    return HistoryManager(session_id)
