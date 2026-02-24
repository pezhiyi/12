#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Order History Manager - 会话历史管理

【系统级强制 Skill】
- 每次用户操作结束后必须调用 commit
- 无论成功或失败都要记录版本
- 禁止任何流程在未调用该 skill 的情况下 return

功能：
- 版本管理（commit/rollback）
- 操作日志记录
- API 调用记录
- 历史查询与摘要

遵循 NAMING_SPEC v2.0:
- 快照目录: history/snapshots/v{NNN}/
- 快照输出统一命名: output.png
- 所有路径使用相对路径
"""

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.path_helper import PathHelper


class HistoryManager:
    """会话历史管理器"""
    
    def __init__(self, session_id: str, sessions_dir: Path = None):
        self.session_id = session_id
        self.sessions_dir = sessions_dir or PROJECT_ROOT / "data" / "sessions"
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
        with open(filepath, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
            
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
        """获取下一个版本号（使用 PathHelper）"""
        # 使用 PathHelper 获取下一个版本号
        next_version = PathHelper.get_next_snapshot_version(self.snapshots_dir)
        self._version_count = int(next_version[1:])  # 更新计数器
        return next_version
        
    def _create_snapshot(self, version_id: str, output_path: str = None) -> str:
        """
        创建版本快照
        
        遵循 NAMING_SPEC v2.0:
        - 快照目录: history/snapshots/{version_id}/
        - 状态文件: state.json
        - 输出文件统一命名: output.png
        """
        snapshot_dir = self.snapshots_dir / version_id
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        
        # 复制当前 state.json
        state_file = self.session_dir / "state.json"
        if state_file.exists():
            shutil.copy(state_file, snapshot_dir / "state.json")
            
        # 复制输出文件（统一命名为 output.png）
        if output_path:
            output_file = Path(output_path)
            if not output_file.is_absolute():
                output_file = self.session_dir / output_path
            if output_file.exists():
                # 统一命名为 output.png（NAMING_SPEC v2.0）
                shutil.copy(output_file, snapshot_dir / "output.png")
                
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
    ) -> Dict[str, Any]:
        """
        记录操作步骤
        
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
        
        # 写入操作日志
        self._write_jsonl(self.operations_file, entry)
        
        # 添加到待提交列表
        self._pending_operations.append({
            "step": step,
            "action": action,
            "duration_ms": duration_ms,
            "status": status
        })
        
        return {"status": "success", "logged": True}
        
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
    ) -> Dict[str, Any]:
        """记录 API 调用"""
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
        
        return {"status": "success", "logged": True}
        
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
    ) -> Dict[str, Any]:
        """
        提交版本（强制调用）
        
        Args:
            instruction: 用户指令原文
            status: 执行状态 (success/failed)
            parsed_intent: 解析后的意图
            output_path: 输出文件路径
            error: 错误信息
            changes: 变更内容
            steps: 执行的步骤
            duration_ms: 总执行时长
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
        
        # 写入版本记录
        self._write_jsonl(self.versions_file, version_record)
        
        # 更新当前版本指针
        self._update_current_version(version_id)
        
        return {
            "status": "success",
            "version_id": version_id,
            "operation_status": status,
            "snapshot_path": snapshot_path
        }
        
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
                
    def list_versions(self, limit: int = None) -> Dict[str, Any]:
        """列出版本历史"""
        versions = self._read_jsonl(self.versions_file)
        if limit:
            versions = versions[-limit:]
        return {
            "status": "success",
            "total": self._version_count,
            "count": len(versions),
            "versions": versions
        }
        
    def get_current(self) -> Dict[str, Any]:
        """获取当前版本"""
        versions = self._read_jsonl(self.versions_file)
        if not versions:
            return {"status": "success", "current_version": None}
        current = versions[-1]
        return {
            "status": "success",
            "current_version": current["version_id"],
            "version_info": current
        }
        
    def get_summary(self) -> Dict[str, Any]:
        """获取历史摘要"""
        versions = self._read_jsonl(self.versions_file)
        operations = self._read_jsonl(self.operations_file)
        api_calls = self._read_jsonl(self.api_calls_file)
        
        # 版本统计
        v_success = sum(1 for v in versions if v.get("result", {}).get("status") == "success")
        v_failed = sum(1 for v in versions if v.get("result", {}).get("status") == "failed")
        
        # 操作统计
        op_success = sum(1 for o in operations if o.get("status") == "success")
        op_failed = sum(1 for o in operations if o.get("status") == "failed")
        total_op_duration = sum(o.get("duration_ms", 0) or 0 for o in operations)
        
        # API 统计
        api_success = sum(1 for a in api_calls if a.get("status") == "success")
        api_failed = sum(1 for a in api_calls if a.get("status") == "failed")
        total_api_duration = sum(a.get("duration_ms", 0) or 0 for a in api_calls)
        total_cost = sum(a.get("cost", 0) or 0 for a in api_calls)
        
        # 步骤分布
        steps = {}
        for op in operations:
            step = op.get("step", "unknown")
            if step not in steps:
                steps[step] = {"count": 0, "success": 0, "failed": 0}
            steps[step]["count"] += 1
            if op.get("status") == "success":
                steps[step]["success"] += 1
            else:
                steps[step]["failed"] += 1
                
        return {
            "status": "success",
            "session_id": self.session_id,
            "summary": {
                "versions": {
                    "total": len(versions),
                    "success": v_success,
                    "failed": v_failed,
                    "current": versions[-1]["version_id"] if versions else None
                },
                "operations": {
                    "total": len(operations),
                    "success": op_success,
                    "failed": op_failed,
                    "total_duration_ms": total_op_duration
                },
                "api_calls": {
                    "total": len(api_calls),
                    "success": api_success,
                    "failed": api_failed,
                    "total_duration_ms": total_api_duration,
                    "total_cost": total_cost
                },
                "steps_breakdown": steps
            },
            "recent_versions": versions[-5:] if versions else []
        }
        
    def rollback(self, target_version: str) -> Dict[str, Any]:
        """
        回滚到指定版本
        
        兼容 v1.0 和 v2.0 快照格式:
        - v1.0: 输出文件保留原名
        - v2.0: 输出文件统一为 output.png
        """
        versions = self._read_jsonl(self.versions_file)
        
        # 查找目标版本
        target = None
        for v in versions:
            if v["version_id"] == target_version:
                target = v
                break
                
        if not target:
            return {"status": "error", "error": f"Version {target_version} not found"}
            
        # 恢复快照
        snapshot_dir = self.session_dir / target["result"]["snapshot_path"]
        
        # 恢复 state.json
        snapshot_state = snapshot_dir / "state.json"
        if snapshot_state.exists():
            shutil.copy(snapshot_state, self.session_dir / "state.json")
            
        # 恢复输出文件
        output_dir = self.session_dir / "output"
        output_dir.mkdir(exist_ok=True)
        
        # 优先查找 output.png (v2.0)，否则查找任意图片文件 (v1.0 兼容)
        output_restored = False
        output_png = snapshot_dir / "output.png"
        if output_png.exists():
            # v2.0 格式：获取下一个输出版本号
            next_version = PathHelper.get_next_output_version(output_dir)
            output_filename = PathHelper.output_filename(next_version)
            shutil.copy(output_png, output_dir / output_filename)
            output_restored = True
            restored_file = f"output/{output_filename}"
        else:
            # v1.0 兼容：查找任意图片文件
            for file in snapshot_dir.iterdir():
                if file.suffix.lower() in [".png", ".jpg", ".jpeg"]:
                    next_version = PathHelper.get_next_output_version(output_dir)
                    output_filename = PathHelper.output_filename(next_version)
                    shutil.copy(file, output_dir / output_filename)
                    output_restored = True
                    restored_file = f"output/{output_filename}"
                    break
                
        # 创建回滚版本记录
        rollback_result = self.commit(
            instruction=f"[ROLLBACK] Rollback to {target_version}",
            status="success",
            parsed_intent={"action": "rollback", "target": target_version},
            output_path=restored_file if output_restored else None,
            changes={"rollback_to": target_version}
        )
        
        return {
            "status": "success",
            "rolled_back_to": target_version,
            "new_version": rollback_result["version_id"],
            "output_file": restored_file if output_restored else None
        }


def main():
    parser = argparse.ArgumentParser(description="Order History Manager - 系统级强制 Skill")
    parser.add_argument("--session-id", required=True, help="Session ID")
    parser.add_argument("--action", required=True,
                       choices=["commit", "log-operation", "log-api", 
                               "list", "summary", "rollback", "current"],
                       help="Action to perform")
    
    # commit 参数
    parser.add_argument("--instruction", help="User instruction")
    parser.add_argument("--parsed-intent", help="Parsed intent (JSON)")
    parser.add_argument("--status", choices=["success", "failed"], help="Status")
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--error", help="Error message")
    parser.add_argument("--changes", help="Changes (JSON)")
    parser.add_argument("--steps", help="Steps (comma-separated)")
    
    # log-operation 参数
    parser.add_argument("--step", help="Processing step")
    parser.add_argument("--operation", help="Operation name")
    parser.add_argument("--params", help="Parameters (JSON)")
    
    # log-api 参数
    parser.add_argument("--api", help="API name")
    parser.add_argument("--model", help="Model name")
    parser.add_argument("--input-data", help="Input data (JSON)")
    parser.add_argument("--cost", type=float, help="Cost estimate")
    
    # 通用参数
    parser.add_argument("--duration", type=int, help="Duration in ms")
    parser.add_argument("--version", help="Version ID")
    parser.add_argument("--limit", type=int, help="Limit results")
    
    args = parser.parse_args()
    
    manager = HistoryManager(args.session_id)
    
    if args.action == "commit":
        if not args.instruction or not args.status:
            print(json.dumps({"status": "error", "error": "--instruction and --status required"}))
            sys.exit(1)
            
        parsed_intent = json.loads(args.parsed_intent) if args.parsed_intent else None
        changes = json.loads(args.changes) if args.changes else None
        steps = args.steps.split(",") if args.steps else None
        
        result = manager.commit(
            instruction=args.instruction,
            status=args.status,
            parsed_intent=parsed_intent,
            output_path=args.output,
            error=args.error,
            changes=changes,
            steps=steps,
            duration_ms=args.duration
        )
        
    elif args.action == "log-operation":
        if not args.step or not args.operation:
            print(json.dumps({"status": "error", "error": "--step and --operation required"}))
            sys.exit(1)
            
        params = json.loads(args.params) if args.params else None
        
        result = manager.log_operation(
            step=args.step,
            action=args.operation,
            params=params,
            duration_ms=args.duration,
            status=args.status or "success",
            output=args.output,
            error=args.error
        )
        
    elif args.action == "log-api":
        if not args.api or not args.model:
            print(json.dumps({"status": "error", "error": "--api and --model required"}))
            sys.exit(1)
            
        input_data = json.loads(args.input_data) if args.input_data else None
        
        result = manager.log_api(
            api=args.api,
            model=args.model,
            input_data=input_data,
            output=args.output,
            duration_ms=args.duration,
            status=args.status or "success",
            error=args.error,
            cost=args.cost
        )
        
    elif args.action == "list":
        result = manager.list_versions(limit=args.limit)
        
    elif args.action == "summary":
        result = manager.get_summary()
        
    elif args.action == "rollback":
        if not args.version:
            print(json.dumps({"status": "error", "error": "--version required"}))
            sys.exit(1)
        result = manager.rollback(args.version)
        
    elif args.action == "current":
        result = manager.get_current()
        
    else:
        result = {"status": "error", "error": "Unknown action"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
