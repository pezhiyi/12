#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Retry Executor - 结构化重试执行器

根据 template config 中的 retry_strategies 配置，
提供结构化的重试决策，Agent 无需每次理解文档。

使用示例:
    from lib.utils.retry_executor import RetryExecutor
    
    executor = RetryExecutor(template_config["retry_strategies"])
    
    # 当发生错误时
    action = executor.handle_error("extraction_failed", context={"step": "extraction"})
    
    if action["action"] == "adjust_params":
        # 执行参数调整
        retry_with_params(action["params"])
    elif action["action"] == "switch_model":
        # 切换模型
        use_model(action["to"])
    elif action["action"] == "abort":
        # 熔断，停止重试
        report_failure(action["reason"])
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class RetryExecutor:
    """
    结构化重试执行器
    
    根据 template config 中的 retry_strategies 配置执行重试。
    提供明确的决策树，Agent 按此执行即可。
    
    Features:
    - 分级重试：每次重试升级策略
    - 熔断机制：达到最大重试次数后停止
    - 日志记录：记录每次重试的决策
    """
    
    def __init__(self, strategies: Dict[str, Any], history_manager=None):
        """
        初始化重试执行器
        
        Args:
            strategies: retry_strategies 配置
            history_manager: 可选的历史管理器，用于记录重试日志
        """
        self.strategies = strategies or {}
        self.history = history_manager
        self.retry_counts: Dict[str, int] = {}
        self.retry_log: List[Dict] = []
    
    def handle_error(
        self,
        error_type: str,
        context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        处理错误，返回重试动作
        
        Args:
            error_type: 错误类型（如 "extraction_failed", "background_residue"）
            context: 上下文信息
            
        Returns:
            dict: 重试动作，包含:
                - action: 动作类型（如 "adjust_params", "switch_model", "abort"）
                - description: 动作说明
                - params: 动作参数（如果有）
                - retry_count: 当前重试次数
                - reason: 原因说明（如果是 abort）
        """
        context = context or {}
        
        # 获取该错误类型的重试策略
        strategy = self.strategies.get(error_type)
        if not strategy:
            return {
                "action": "abort",
                "reason": f"No retry strategy defined for: {error_type}",
                "suggestion": "Check template config retry_strategies"
            }
        
        # 生成唯一的重试 key（错误类型 + 步骤）
        retry_key = f"{error_type}_{context.get('step', 'unknown')}"
        current_retry = self.retry_counts.get(retry_key, 0)
        
        # 检查是否超过最大重试次数
        max_retries = strategy.get("max_retries", 3)
        if current_retry >= max_retries:
            return self._trigger_circuit_breaker(strategy, error_type, current_retry)
        
        # 获取当前重试应执行的动作
        escalation = strategy.get("escalation", [])
        
        if current_retry < len(escalation):
            action_config = escalation[current_retry]
            self.retry_counts[retry_key] = current_retry + 1
            
            # 构建动作结果
            result = {
                "action": action_config.get("action", "unknown"),
                "description": action_config.get("description", ""),
                "retry_count": current_retry + 1,
                "max_retries": max_retries,
                "error_type": error_type
            }
            
            # 复制其他参数（如 params, to, from 等）
            for key in ["params", "to", "from", "model", "strategy", "bounds", "scale"]:
                if key in action_config:
                    result[key] = action_config[key]
            
            # 记录重试日志
            self._log_retry(error_type, context, result)
            
            return result
        
        # 如果 escalation 列表已用完
        return self._trigger_circuit_breaker(strategy, error_type, current_retry)
    
    def _trigger_circuit_breaker(
        self,
        strategy: Dict,
        error_type: str,
        retry_count: int
    ) -> Dict[str, Any]:
        """触发熔断"""
        breaker = strategy.get("circuit_breaker", {})
        
        result = {
            "action": breaker.get("action", "abort"),
            "reason": f"Max retries ({retry_count}) reached for: {error_type}",
            "error_type": error_type,
            "retry_count": retry_count,
            "circuit_breaker_triggered": True,
            "report": self._generate_failure_report(error_type)
        }
        
        self._log_retry(error_type, {}, result, is_circuit_breaker=True)
        
        return result
    
    def _generate_failure_report(self, error_type: str) -> Dict:
        """生成失败报告"""
        relevant_logs = [
            log for log in self.retry_log 
            if log.get("error_type") == error_type
        ]
        
        return {
            "error_type": error_type,
            "total_attempts": len(relevant_logs),
            "attempts": relevant_logs,
            "suggestion": self._get_failure_suggestion(error_type)
        }
    
    def _get_failure_suggestion(self, error_type: str) -> str:
        """获取失败建议"""
        suggestions = {
            "extraction_failed": "图片可能不适合自动抠图，考虑手动处理或使用其他图片",
            "background_residue": "背景过于复杂，建议使用更简洁背景的图片",
            "composition_overlap": "主体过大或过多，考虑减少主体数量或使用不同模板",
            "out_of_bounds": "主体无法放入安全区域，考虑缩小主体或调整模板",
            "text_garbled": "字体渲染失败，检查字体文件是否存在",
            "quality_too_low": "输入图片质量过低，建议使用更高分辨率的原图"
        }
        return suggestions.get(error_type, "请检查输入并重试")
    
    def _log_retry(
        self,
        error_type: str,
        context: Dict,
        result: Dict,
        is_circuit_breaker: bool = False
    ):
        """记录重试日志"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "error_type": error_type,
            "context": context,
            "action": result.get("action"),
            "retry_count": result.get("retry_count"),
            "is_circuit_breaker": is_circuit_breaker
        }
        
        self.retry_log.append(log_entry)
        
        # 如果有历史管理器，也记录到历史
        if self.history:
            self.history.log_operation(
                step="retry",
                action=result.get("action"),
                params={
                    "error_type": error_type,
                    "retry_count": result.get("retry_count"),
                    "is_circuit_breaker": is_circuit_breaker
                }
            )
    
    def reset(self, error_type: Optional[str] = None):
        """
        重置重试计数
        
        Args:
            error_type: 如果指定，只重置该错误类型的计数；否则重置全部
        """
        if error_type:
            keys_to_remove = [
                k for k in self.retry_counts 
                if k.startswith(error_type)
            ]
            for k in keys_to_remove:
                del self.retry_counts[k]
        else:
            self.retry_counts.clear()
    
    def get_retry_count(self, error_type: str, step: str = "unknown") -> int:
        """获取当前重试次数"""
        retry_key = f"{error_type}_{step}"
        return self.retry_counts.get(retry_key, 0)
    
    def get_retry_log(self) -> List[Dict]:
        """获取重试日志"""
        return self.retry_log.copy()
    
    def get_available_strategies(self) -> List[str]:
        """获取可用的重试策略列表"""
        return list(self.strategies.keys())
    
    def get_strategy_info(self, error_type: str) -> Optional[Dict]:
        """获取指定策略的详细信息"""
        strategy = self.strategies.get(error_type)
        if not strategy:
            return None
        
        return {
            "error_type": error_type,
            "max_retries": strategy.get("max_retries", 3),
            "escalation_steps": len(strategy.get("escalation", [])),
            "escalation": [
                {
                    "retry": i + 1,
                    "action": step.get("action"),
                    "description": step.get("description")
                }
                for i, step in enumerate(strategy.get("escalation", []))
            ],
            "circuit_breaker": strategy.get("circuit_breaker")
        }


def create_retry_executor(template_config: Dict, history_manager=None) -> RetryExecutor:
    """
    从模板配置创建重试执行器
    
    Args:
        template_config: 完整的模板配置
        history_manager: 可选的历史管理器
        
    Returns:
        RetryExecutor 实例
    """
    strategies = template_config.get("retry_strategies", {})
    return RetryExecutor(strategies, history_manager)


# ============================================================
# 命令行接口（用于测试和调试）
# ============================================================

if __name__ == "__main__":
    import argparse
    import json
    
    parser = argparse.ArgumentParser(description="Retry Executor - 测试重试策略")
    parser.add_argument("--config", type=str, help="模板配置文件路径")
    parser.add_argument("--error", type=str, required=True, help="错误类型")
    parser.add_argument("--step", type=str, default="unknown", help="当前步骤")
    parser.add_argument("--simulate", type=int, default=1, help="模拟重试次数")
    parser.add_argument("--list", action="store_true", help="列出可用策略")
    
    args = parser.parse_args()
    
    # 加载配置
    if args.config:
        config_path = Path(args.config)
        if config_path.exists():
            config = json.loads(config_path.read_text(encoding="utf-8"))
            strategies = config.get("retry_strategies", {})
        else:
            print(f"配置文件不存在: {args.config}")
            sys.exit(1)
    else:
        # 使用默认测试策略
        strategies = {
            "extraction_failed": {
                "max_retries": 3,
                "escalation": [
                    {"retry": 1, "action": "adjust_params", "description": "调整参数"},
                    {"retry": 2, "action": "switch_model", "description": "切换模型", "to": "rembg"},
                    {"retry": 3, "action": "fallback", "description": "使用备选方案"}
                ],
                "circuit_breaker": {"action": "abort_with_report"}
            }
        }
    
    executor = RetryExecutor(strategies)
    
    if args.list:
        print("可用的重试策略：")
        for strategy in executor.get_available_strategies():
            info = executor.get_strategy_info(strategy)
            print(f"\n  {strategy}:")
            print(f"    最大重试: {info['max_retries']}")
            for step in info['escalation']:
                print(f"    第{step['retry']}次: {step['action']} - {step['description']}")
    else:
        print(f"模拟 {args.simulate} 次重试: {args.error}")
        print("-" * 50)
        
        for i in range(args.simulate):
            result = executor.handle_error(args.error, context={"step": args.step})
            print(f"\n第 {i+1} 次:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            if result.get("action") == "abort":
                print("\n熔断触发，停止重试")
                break
