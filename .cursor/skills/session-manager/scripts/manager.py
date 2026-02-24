#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Session Manager - 会话管理脚本

管理设计会话的创建、加载、状态保存
遵循 NAMING_SPEC v2.0 规范

目录结构:
  data/sessions/{session_id}/
  ├── input/              # 用户输入
  ├── output/             # 最终输出（所有版本）
  ├── work/               # 工作目录
  ├── config/             # 配置文件
  ├── history/snapshots/  # 版本快照
  └── state.json          # 会话状态

核心原则: 所有输出不覆盖，全部新增保留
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

from lib.utils.logger import get_logger
from lib.utils.path_helper import PathHelper

logger = get_logger(__name__)

# State schema 版本
STATE_SCHEMA_VERSION = "2.0"


class SessionManager:
    """会话管理器 (NAMING_SPEC v2.0)"""
    
    def __init__(self, sessions_dir: Path = None):
        self.sessions_dir = sessions_dir or PROJECT_ROOT / "data" / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        
    def create_session(
        self,
        session_id: str = None,
        template_id: str = None,
        task_type: str = "poster",
        input_files: List[str] = None,
        input_type: str = "img"
    ) -> Dict[str, Any]:
        """
        创建新会话
        
        Args:
            session_id: 会话 ID（可选，不指定则自动生成）
            template_id: 模板 ID
            task_type: 任务类型 (poster/edit/generate/collage/text/enhance)
            input_files: 输入文件路径列表
            input_type: 输入文件类型 (img/bg/fg/ref/mask)
            
        Returns:
            Dict: 创建结果
        """
        # 自动生成会话 ID
        if not session_id:
            session_id = PathHelper.generate_session_id()
            logger.info(f"Auto-generated session ID: {session_id}")
        
        session_dir = self.sessions_dir / session_id
        
        if session_dir.exists():
            logger.warning(f"Session {session_id} already exists")
            return {"status": "error", "error": "Session already exists"}
            
        # 创建目录结构（使用 PathHelper）
        dirs = PathHelper.create_session_structure(session_dir)
        logger.info(f"Created session structure: {session_dir}")
            
        # 复制输入文件（使用新命名规范）
        input_records = []
        if input_files:
            input_dir = dirs["input"]
            for src in input_files:
                src_path = Path(src)
                if not src_path.exists():
                    logger.error(f"Input file not found: {src}")
                    shutil.rmtree(session_dir, ignore_errors=True)
                    return {"status": "error", "error": f"Input file not found: {src}"}
                
                # 获取下一个索引
                index = PathHelper.get_next_input_index(input_dir, input_type)
                ext = src_path.suffix.lstrip('.').lower()
                dst_name = PathHelper.input_filename(input_type, index, ext)
                dst_path = input_dir / dst_name
                
                shutil.copy(src_path, dst_path)
                
                # 验证复制成功
                if not dst_path.exists() or dst_path.stat().st_size == 0:
                    logger.error(f"File copy failed: {src} -> {dst_path}")
                    shutil.rmtree(session_dir, ignore_errors=True)
                    return {"status": "error", "error": f"File copy failed: {src}"}
                
                # 记录相对路径
                rel_path = f"input/{dst_name}"
                input_records.append(rel_path)
                logger.info(f"Copied input file: {src} -> {rel_path}")
                    
        now = datetime.now().isoformat()
        
        # 创建 state.json (v2.0 schema)
        state = {
            "schema_version": STATE_SCHEMA_VERSION,
            "session_id": session_id,
            "task_type": task_type,
            "template_id": template_id,
            "created_at": now,
            "updated_at": now,
            
            "input": {
                "files": input_records,
                "user_text": None
            },
            
            "workflow": {
                "current_step": 0,
                "steps": []
            },
            
            "output": {
                "versions": [],
                "current": None,
                "current_file": None
            }
        }
        self._save_json(session_dir / "state.json", state)
        
        # 创建 meta.json（保持向后兼容）
        meta = {
            "session_id": session_id,
            "created_at": now,
            "updated_at": now,
            "template_id": template_id,
            "task_type": task_type,
            "schema_version": STATE_SCHEMA_VERSION,
            "status": "pending",
            "total_iterations": 0,
            "total_api_calls": 0,
            "total_cost_estimate": 0,
            "tags": [],
            "user_satisfaction": None,
            "notes": ""
        }
        self._save_json(session_dir / "meta.json", meta)
        
        logger.info(f"Created session: {session_id} (schema v{STATE_SCHEMA_VERSION})")
        
        return {
            "status": "success",
            "session_id": session_id,
            "path": str(session_dir),
            "schema_version": STATE_SCHEMA_VERSION,
            "input_files": input_records
        }
    
    def add_workflow_step(
        self,
        session_id: str,
        action: str,
        status: str = "pending"
    ) -> Dict[str, Any]:
        """
        添加工作流步骤
        
        Args:
            session_id: 会话 ID
            action: 动作类型 (extract/edit/generate/compose/layout/enhance/...)
            status: 状态 (pending/in_progress/completed)
            
        Returns:
            Dict: 包含步骤编号和目录路径
        """
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
        
        state = self._load_json(session_dir / "state.json")
        work_dir = session_dir / "work"
        
        # 获取下一个步骤编号
        step_num = PathHelper.get_next_step_num(work_dir)
        
        # 创建步骤目录
        step_dirname = PathHelper.step_dirname(step_num, action)
        step_dir = work_dir / step_dirname
        step_dir.mkdir(parents=True, exist_ok=True)
        
        # 添加到 workflow
        step_record = {
            "step": step_num,
            "action": action,
            "status": status,
            "executions": [],
            "current": None
        }
        state["workflow"]["steps"].append(step_record)
        state["workflow"]["current_step"] = step_num
        state["updated_at"] = datetime.now().isoformat()
        
        self._save_json(session_dir / "state.json", state)
        
        return {
            "status": "success",
            "step": step_num,
            "action": action,
            "step_dir": f"work/{step_dirname}"
        }
    
    def add_step_execution(
        self,
        session_id: str,
        step_num: int,
        result_file: str
    ) -> Dict[str, Any]:
        """
        记录步骤执行结果（不覆盖模式）
        
        Args:
            session_id: 会话 ID
            step_num: 步骤编号
            result_file: 结果文件的相对路径
            
        Returns:
            Dict: 执行记录
        """
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
        
        state = self._load_json(session_dir / "state.json")
        
        # 查找步骤
        step_info = None
        for s in state["workflow"]["steps"]:
            if s["step"] == step_num:
                step_info = s
                break
        
        if not step_info:
            return {"status": "error", "error": f"Step {step_num} not found"}
        
        # 计算序号
        seq = len(step_info["executions"]) + 1
        
        # 添加执行记录
        execution = {
            "seq": seq,
            "file": result_file,
            "ts": datetime.now().isoformat()
        }
        step_info["executions"].append(execution)
        step_info["current"] = result_file
        step_info["status"] = "completed"
        
        state["updated_at"] = datetime.now().isoformat()
        self._save_json(session_dir / "state.json", state)
        
        return {
            "status": "success",
            "step": step_num,
            "seq": seq,
            "file": result_file
        }
    
    def add_output_version(
        self,
        session_id: str,
        output_file: str,
        from_step: int = None
    ) -> Dict[str, Any]:
        """
        添加输出版本（不覆盖模式）
        
        Args:
            session_id: 会话 ID
            output_file: 输出文件的相对路径
            from_step: 来源步骤编号
            
        Returns:
            Dict: 版本信息
        """
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
        
        state = self._load_json(session_dir / "state.json")
        
        # 从文件名提取版本号
        filename = Path(output_file).name
        version = None
        if filename.startswith("final_v"):
            version = filename.replace("final_", "").replace(".png", "")
        else:
            # 自动计算版本号
            output_dir = session_dir / "output"
            version = PathHelper.get_next_output_version(output_dir)
        
        # 添加版本记录
        version_record = {
            "version": version,
            "file": output_file,
            "ts": datetime.now().isoformat(),
            "from_step": from_step
        }
        state["output"]["versions"].append(version_record)
        state["output"]["current"] = version
        state["output"]["current_file"] = output_file
        
        state["updated_at"] = datetime.now().isoformat()
        self._save_json(session_dir / "state.json", state)
        
        return {
            "status": "success",
            "version": version,
            "file": output_file
        }
        
    def load_session(self, session_id: str) -> Dict[str, Any]:
        """加载会话"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
            
        state = self._load_json(session_dir / "state.json")
        meta = self._load_json(session_dir / "meta.json")
        
        # 检测 schema 版本
        schema_version = state.get("schema_version", "1.0")
        
        return {
            "status": "success",
            "session_id": session_id,
            "schema_version": schema_version,
            "state": state,
            "meta": meta
        }
        
    def get_status(self, session_id: str) -> Dict[str, Any]:
        """获取会话状态"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
            
        state = self._load_json(session_dir / "state.json")
        meta = self._load_json(session_dir / "meta.json")
        
        schema_version = state.get("schema_version", "1.0")
        
        # 列出输出文件
        output_dir = session_dir / "output"
        outputs = []
        if output_dir.exists():
            for f in output_dir.glob("final_v*.png"):
                outputs.append(f.name)
            outputs.sort()
        
        # v2.0 格式
        if schema_version == "2.0":
            workflow = state.get("workflow", {})
            output_info = state.get("output", {})
            
            return {
                "status": "success",
                "session_id": session_id,
                "schema_version": schema_version,
                "task_type": state.get("task_type"),
                "template_id": state.get("template_id"),
                "session_status": meta.get("status"),
                "current_step": workflow.get("current_step", 0),
                "total_steps": len(workflow.get("steps", [])),
                "current_output": output_info.get("current"),
                "total_outputs": len(output_info.get("versions", [])),
                "outputs": outputs,
                "created_at": state.get("created_at"),
                "updated_at": state.get("updated_at")
            }
        
        # v1.0 格式（向后兼容）
        return {
            "status": "success",
            "session_id": session_id,
            "schema_version": schema_version,
            "template_id": meta.get("template_id"),
            "session_status": meta.get("status"),
            "mode": state.get("mode"),
            "outputs": outputs,
            "created_at": meta.get("created_at"),
            "updated_at": meta.get("updated_at")
        }
        
    def save_state(self, session_id: str, state: Dict) -> Dict[str, Any]:
        """保存状态"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
            
        state["updated_at"] = datetime.now().isoformat()
        self._save_json(session_dir / "state.json", state)
        
        # 更新 meta
        meta = self._load_json(session_dir / "meta.json")
        meta["updated_at"] = state["updated_at"]
        self._save_json(session_dir / "meta.json", meta)
        
        return {"status": "success"}
    
    def set_user_text(self, session_id: str, text: str) -> Dict[str, Any]:
        """设置用户文本"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
        
        state = self._load_json(session_dir / "state.json")
        
        if "input" not in state:
            state["input"] = {"files": [], "user_text": None}
        
        state["input"]["user_text"] = text
        state["updated_at"] = datetime.now().isoformat()
        
        self._save_json(session_dir / "state.json", state)
        
        return {"status": "success", "user_text": text}
        
    def rollback_step(self, session_id: str, step_num: int, seq: int) -> Dict[str, Any]:
        """回滚到步骤的某次执行"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
            
        state = self._load_json(session_dir / "state.json")
        
        # 查找步骤
        step_info = None
        for s in state["workflow"]["steps"]:
            if s["step"] == step_num:
                step_info = s
                break
        
        if not step_info:
            return {"status": "error", "error": f"Step {step_num} not found"}
        
        # 查找执行记录
        target_exec = None
        for e in step_info["executions"]:
            if e["seq"] == seq:
                target_exec = e
                break
        
        if not target_exec:
            return {"status": "error", "error": f"Execution {seq} not found in step {step_num}"}
        
        # 更新 current
        step_info["current"] = target_exec["file"]
        state["updated_at"] = datetime.now().isoformat()
        
        self._save_json(session_dir / "state.json", state)
        
        logger.info(f"Rolled back step {step_num} to execution {seq}")
        
        return {
            "status": "success",
            "step": step_num,
            "seq": seq,
            "current": target_exec["file"]
        }
    
    def rollback_output(self, session_id: str, version: str) -> Dict[str, Any]:
        """回滚到指定输出版本"""
        session_dir = self.sessions_dir / session_id
        
        if not session_dir.exists():
            return {"status": "error", "error": "Session not found"}
            
        state = self._load_json(session_dir / "state.json")
        
        # 查找版本
        target_version = None
        for v in state["output"]["versions"]:
            if v["version"] == version:
                target_version = v
                break
        
        if not target_version:
            return {"status": "error", "error": f"Version {version} not found"}
        
        # 更新 current
        state["output"]["current"] = version
        state["output"]["current_file"] = target_version["file"]
        state["updated_at"] = datetime.now().isoformat()
        
        self._save_json(session_dir / "state.json", state)
        
        logger.info(f"Rolled back output to version {version}")
        
        return {
            "status": "success",
            "version": version,
            "file": target_version["file"]
        }
        
    def list_sessions(self) -> List[Dict[str, Any]]:
        """列出所有会话"""
        sessions = []
        
        for session_dir in self.sessions_dir.iterdir():
            if session_dir.is_dir():
                meta_path = session_dir / "meta.json"
                state_path = session_dir / "state.json"
                
                if meta_path.exists():
                    meta = self._load_json(meta_path)
                    state = self._load_json(state_path) if state_path.exists() else {}
                    
                    sessions.append({
                        "session_id": meta.get("session_id"),
                        "template_id": meta.get("template_id"),
                        "task_type": meta.get("task_type") or state.get("task_type"),
                        "schema_version": state.get("schema_version", "1.0"),
                        "status": meta.get("status"),
                        "created_at": meta.get("created_at")
                    })
                    
        return sorted(sessions, key=lambda x: x.get("created_at", ""), reverse=True)
        
    def _save_json(self, path: Path, data: Dict):
        """保存 JSON 文件"""
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        
    def _load_json(self, path: Path) -> Dict:
        """加载 JSON 文件"""
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return {}


def main():
    parser = argparse.ArgumentParser(description="Session Manager (NAMING_SPEC v2.0)")
    parser.add_argument("--action", required=True,
                       choices=["create", "load", "status", "save", "list",
                               "add-step", "add-execution", "add-output",
                               "rollback-step", "rollback-output", "set-text"],
                       help="Action to perform")
    parser.add_argument("--session-id", help="Session ID (auto-generated if not provided for create)")
    parser.add_argument("--template", help="Template ID")
    parser.add_argument("--task-type", default="poster",
                       choices=["poster", "edit", "generate", "collage", "text", "enhance"],
                       help="Task type")
    parser.add_argument("--input", nargs="*", default=[], help="Input files")
    parser.add_argument("--input-type", default="img",
                       choices=["img", "bg", "fg", "ref", "mask"],
                       help="Input file type")
    parser.add_argument("--step", type=int, help="Step number")
    parser.add_argument("--action-type", help="Action type for step (extract/edit/compose/...)")
    parser.add_argument("--file", help="Result file path")
    parser.add_argument("--version", help="Version ID")
    parser.add_argument("--seq", type=int, help="Execution sequence number")
    parser.add_argument("--text", help="User text")
    
    args = parser.parse_args()
    
    manager = SessionManager()
    
    if args.action == "create":
        result = manager.create_session(
            session_id=args.session_id,
            template_id=args.template,
            task_type=args.task_type,
            input_files=args.input,
            input_type=args.input_type
        )
        
    elif args.action == "load":
        if not args.session_id:
            print(json.dumps({"status": "error", "error": "session-id required"}))
            return
        result = manager.load_session(args.session_id)
        
    elif args.action == "status":
        if not args.session_id:
            print(json.dumps({"status": "error", "error": "session-id required"}))
            return
        result = manager.get_status(args.session_id)
        
    elif args.action == "add-step":
        if not args.session_id or not args.action_type:
            print(json.dumps({"status": "error", "error": "session-id and action-type required"}))
            return
        result = manager.add_workflow_step(args.session_id, args.action_type)
        
    elif args.action == "add-execution":
        if not args.session_id or not args.step or not args.file:
            print(json.dumps({"status": "error", "error": "session-id, step, and file required"}))
            return
        result = manager.add_step_execution(args.session_id, args.step, args.file)
        
    elif args.action == "add-output":
        if not args.session_id or not args.file:
            print(json.dumps({"status": "error", "error": "session-id and file required"}))
            return
        result = manager.add_output_version(args.session_id, args.file, args.step)
        
    elif args.action == "rollback-step":
        if not args.session_id or not args.step or not args.seq:
            print(json.dumps({"status": "error", "error": "session-id, step, and seq required"}))
            return
        result = manager.rollback_step(args.session_id, args.step, args.seq)
        
    elif args.action == "rollback-output":
        if not args.session_id or not args.version:
            print(json.dumps({"status": "error", "error": "session-id and version required"}))
            return
        result = manager.rollback_output(args.session_id, args.version)
        
    elif args.action == "set-text":
        if not args.session_id or not args.text:
            print(json.dumps({"status": "error", "error": "session-id and text required"}))
            return
        result = manager.set_user_text(args.session_id, args.text)
        
    elif args.action == "list":
        sessions = manager.list_sessions()
        result = {"status": "success", "sessions": sessions}
        
    else:
        result = {"status": "error", "error": "Unknown action"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
