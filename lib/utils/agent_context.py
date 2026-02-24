#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Agent Context Manager - Agent 上下文管理器

缓存 Agent 决策所需的信息，避免重复读取模板配置。
保持决策一致性，记录决策日志。

使用示例:
    from lib.utils.agent_context import AgentContextManager
    
    # 初始化
    ctx = AgentContextManager(session_dir)
    
    # 会话开始时初始化上下文
    ctx.initialize(template_config, variant_config)
    
    # 后续介入时获取缓存的上下文
    context = ctx.get_context()
    
    # 记录决策
    ctx.log_decision("variant_select", "double", "detected 2 subjects")
    
    # 获取之前的决策
    previous = ctx.get_decision("variant_select")
    
    # 记录质量检查结果
    ctx.save_quality_report("after_extraction", report)
"""

import sys
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class AgentContextManager:
    """
    Agent 上下文管理器
    
    管理 Agent 在会话中的决策上下文，包括：
    - 缓存的模板信息
    - 决策日志
    - 质量检查报告
    
    所有数据存储在 state.json 的 agent_context 字段中。
    """
    
    def __init__(self, session_dir: Path):
        """
        初始化上下文管理器
        
        Args:
            session_dir: 会话目录路径
        """
        if isinstance(session_dir, str):
            session_dir = Path(session_dir)
        
        self.session_dir = session_dir
        self.state_file = session_dir / "state.json"
        self._context: Optional[Dict] = None
        self._state: Optional[Dict] = None
    
    def _load_state(self) -> Dict:
        """加载 state.json"""
        if self._state is not None:
            return self._state
        
        if self.state_file.exists():
            try:
                self._state = json.loads(
                    self.state_file.read_text(encoding="utf-8")
                )
            except Exception:
                self._state = {}
        else:
            self._state = {}
        
        return self._state
    
    def _save_state(self):
        """保存 state.json"""
        if self._state is None:
            return
        
        self._state["updated_at"] = datetime.now().isoformat()
        
        # 确保目录存在
        self.session_dir.mkdir(parents=True, exist_ok=True)
        
        self.state_file.write_text(
            json.dumps(self._state, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
    
    def initialize(
        self,
        template_config: Dict,
        variant_config: Optional[Dict] = None
    ) -> Dict:
        """
        初始化 Agent 上下文（会话开始时调用一次）
        
        Args:
            template_config: 完整的模板配置
            variant_config: 变体配置（可选）
            
        Returns:
            初始化后的上下文
        """
        state = self._load_state()
        
        # 提取关键信息
        agent_summary = template_config.get("_agent_summary", {})
        template_meta = template_config.get("template_meta", {})
        
        context = {
            "cached_at": datetime.now().isoformat(),
            "version": "1.0",
            
            # 模板摘要
            "template_summary": {
                "task_type": agent_summary.get("task_type"),
                "extraction_target": agent_summary.get("extraction_target"),
                "composition_shape": agent_summary.get("composition_shape"),
                "text_enabled": agent_summary.get("text_enabled"),
                "max_subjects": agent_summary.get("max_subjects")
            },
            
            # 模板元数据
            "template_meta": {
                "category": template_meta.get("category"),
                "subject_type": template_meta.get("subject_type"),
                "design_style": template_meta.get("design_style"),
                "target_product": template_meta.get("target_product")
            },
            
            # 变体信息
            "variant": None,
            
            # 关键参数
            "key_params": {},
            
            # 质量基线
            "quality_baseline": {
                "visual_inspection_enabled": template_config.get("visual_inspection", {}).get("enabled", True),
                "checkpoints": list(template_config.get("visual_inspection", {}).get("checkpoints", {}).keys())
            },
            
            # 决策日志
            "decisions_log": [],
            
            # 质量检查报告
            "quality_reports": {}
        }
        
        # 如果有变体配置，添加变体信息
        if variant_config:
            variant_summary = variant_config.get("_variant_summary", {})
            context["variant"] = {
                "id": variant_summary.get("id"),
                "subject_count": variant_summary.get("subject_count"),
                "reference_image": variant_summary.get("reference_image")
            }
            
            # 提取关键参数
            context["key_params"] = self._extract_key_params(variant_config)
        
        # 保存到 state
        state["agent_context"] = context
        self._state = state
        self._context = context
        self._save_state()
        
        return context
    
    def _extract_key_params(self, variant_config: Dict) -> Dict:
        """从变体配置中提取关键参数"""
        key_params = {}
        
        # 从 layout.subjects 提取
        layout = variant_config.get("layout", {})
        subjects = layout.get("subjects", [])
        
        for i, subject in enumerate(subjects):
            subject_key = f"subject_{chr(ord('a') + i)}"
            key_params[subject_key] = {
                "scale": subject.get("scale"),
                "anchor": subject.get("anchor"),
                "z_index": subject.get("z_index")
            }
        
        # 提取 _variant_summary 中的 key_params
        variant_summary = variant_config.get("_variant_summary", {})
        if "key_params" in variant_summary:
            key_params.update(variant_summary["key_params"])
        
        return key_params
    
    def get_context(self) -> Dict:
        """
        获取缓存的上下文
        
        Returns:
            上下文字典，如果未初始化则返回空字典
        """
        if self._context is not None:
            return self._context
        
        state = self._load_state()
        self._context = state.get("agent_context", {})
        return self._context
    
    def update_context(self, updates: Dict):
        """
        更新上下文中的特定字段
        
        Args:
            updates: 要更新的字段
        """
        context = self.get_context()
        
        for key, value in updates.items():
            if isinstance(value, dict) and key in context and isinstance(context[key], dict):
                # 深度合并字典
                context[key].update(value)
            else:
                context[key] = value
        
        context["updated_at"] = datetime.now().isoformat()
        
        state = self._load_state()
        state["agent_context"] = context
        self._state = state
        self._context = context
        self._save_state()
    
    def log_decision(self, step: str, decision: str, reason: str):
        """
        记录 Agent 决策
        
        Args:
            step: 决策步骤（如 "variant_select", "extraction_mode"）
            decision: 决策结果
            reason: 决策原因
        """
        context = self.get_context()
        
        decisions_log = context.setdefault("decisions_log", [])
        
        entry = {
            "timestamp": datetime.now().isoformat(),
            "step": step,
            "decision": decision,
            "reason": reason
        }
        
        decisions_log.append(entry)
        
        self.update_context({"decisions_log": decisions_log})
    
    def get_decision(self, step: str) -> Optional[Dict]:
        """
        获取之前做过的决策
        
        Args:
            step: 决策步骤
            
        Returns:
            决策记录，如果不存在则返回 None
        """
        context = self.get_context()
        decisions_log = context.get("decisions_log", [])
        
        # 返回最后一个匹配的决策
        for decision in reversed(decisions_log):
            if decision.get("step") == step:
                return decision
        
        return None
    
    def get_all_decisions(self) -> List[Dict]:
        """获取所有决策记录"""
        context = self.get_context()
        return context.get("decisions_log", [])
    
    def save_quality_report(self, checkpoint: str, report: Dict):
        """
        保存质量检查报告
        
        Args:
            checkpoint: 检查点名称（如 "after_extraction"）
            report: 检查报告
        """
        context = self.get_context()
        
        quality_reports = context.setdefault("quality_reports", {})
        
        report["timestamp"] = datetime.now().isoformat()
        quality_reports[checkpoint] = report
        
        self.update_context({"quality_reports": quality_reports})
    
    def get_quality_report(self, checkpoint: str) -> Optional[Dict]:
        """
        获取指定检查点的质量报告
        
        Args:
            checkpoint: 检查点名称
            
        Returns:
            质量报告，如果不存在则返回 None
        """
        context = self.get_context()
        return context.get("quality_reports", {}).get(checkpoint)
    
    def get_all_quality_reports(self) -> Dict[str, Dict]:
        """获取所有质量检查报告"""
        context = self.get_context()
        return context.get("quality_reports", {})
    
    def get_template_summary(self) -> Dict:
        """获取缓存的模板摘要"""
        context = self.get_context()
        return context.get("template_summary", {})
    
    def get_variant_info(self) -> Optional[Dict]:
        """获取缓存的变体信息"""
        context = self.get_context()
        return context.get("variant")
    
    def get_key_params(self) -> Dict:
        """获取缓存的关键参数"""
        context = self.get_context()
        return context.get("key_params", {})
    
    def is_initialized(self) -> bool:
        """检查上下文是否已初始化"""
        context = self.get_context()
        return bool(context.get("cached_at"))
    
    def get_reference_image_path(self) -> Optional[str]:
        """获取参考图路径"""
        variant = self.get_variant_info()
        if variant:
            return variant.get("reference_image")
        return None
    
    def set_variant(self, variant_id: str, variant_config: Dict):
        """
        设置/更新变体信息
        
        Args:
            variant_id: 变体 ID
            variant_config: 变体配置
        """
        variant_summary = variant_config.get("_variant_summary", {})
        
        variant_info = {
            "id": variant_id,
            "subject_count": variant_summary.get("subject_count"),
            "reference_image": variant_summary.get("reference_image")
        }
        
        key_params = self._extract_key_params(variant_config)
        
        self.update_context({
            "variant": variant_info,
            "key_params": key_params
        })
        
        # 记录决策
        self.log_decision(
            "variant_select",
            variant_id,
            f"Selected variant for {variant_summary.get('subject_count')} subjects"
        )
    
    def get_summary(self) -> Dict:
        """
        获取上下文摘要（用于 Agent 快速参考）
        
        Returns:
            包含关键信息的摘要
        """
        context = self.get_context()
        
        return {
            "initialized": self.is_initialized(),
            "cached_at": context.get("cached_at"),
            "task_type": context.get("template_summary", {}).get("task_type"),
            "variant": context.get("variant", {}).get("id") if context.get("variant") else None,
            "subject_count": context.get("variant", {}).get("subject_count") if context.get("variant") else None,
            "reference_image": self.get_reference_image_path(),
            "decisions_count": len(context.get("decisions_log", [])),
            "quality_reports": list(context.get("quality_reports", {}).keys()),
            "checkpoints_pending": self._get_pending_checkpoints()
        }
    
    def _get_pending_checkpoints(self) -> List[str]:
        """获取尚未完成检查的检查点"""
        context = self.get_context()
        all_checkpoints = context.get("quality_baseline", {}).get("checkpoints", [])
        completed = list(context.get("quality_reports", {}).keys())
        return [cp for cp in all_checkpoints if cp not in completed]


def get_agent_context(session_dir: Path) -> AgentContextManager:
    """
    获取 Agent 上下文管理器
    
    Args:
        session_dir: 会话目录
        
    Returns:
        AgentContextManager 实例
    """
    return AgentContextManager(session_dir)


# ============================================================
# 命令行接口（用于测试和调试）
# ============================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Agent Context Manager - 测试")
    parser.add_argument("--session-dir", type=str, required=True, help="会话目录")
    parser.add_argument("--action", type=str, choices=["summary", "decisions", "reports", "init"],
                       default="summary", help="操作类型")
    parser.add_argument("--template-config", type=str, help="模板配置文件（init 时需要）")
    
    args = parser.parse_args()
    
    session_dir = Path(args.session_dir)
    ctx = AgentContextManager(session_dir)
    
    if args.action == "init":
        if not args.template_config:
            print("Error: --template-config required for init action")
            sys.exit(1)
        
        config_path = Path(args.template_config)
        if not config_path.exists():
            print(f"Error: Config file not found: {config_path}")
            sys.exit(1)
        
        config = json.loads(config_path.read_text(encoding="utf-8"))
        context = ctx.initialize(config)
        print("Context initialized:")
        print(json.dumps(context, indent=2, ensure_ascii=False))
    
    elif args.action == "summary":
        summary = ctx.get_summary()
        print("Context Summary:")
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    
    elif args.action == "decisions":
        decisions = ctx.get_all_decisions()
        print(f"Decisions ({len(decisions)}):")
        for d in decisions:
            print(f"  [{d['timestamp']}] {d['step']}: {d['decision']} - {d['reason']}")
    
    elif args.action == "reports":
        reports = ctx.get_all_quality_reports()
        print(f"Quality Reports ({len(reports)}):")
        for checkpoint, report in reports.items():
            passed = report.get("overall", {}).get("passed", "unknown")
            print(f"  {checkpoint}: passed={passed}")
