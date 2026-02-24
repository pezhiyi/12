"""通用工具模块"""

from .logger import get_logger, setup_logger
from .config import load_config, save_config
from .history_manager import HistoryManager
from .retry_executor import RetryExecutor, create_retry_executor
from .agent_context import AgentContextManager, get_agent_context
from .cache import ExtractionCache, CachedExtractor
from .checkpoint import CheckpointManager, PipelineExecutor
from .encoding import decode_base64_text, encode_text_to_base64, get_text_with_b64_fallback
from .env_loader import get_replicate_token
from .path_helper import PathHelper, generate_session_id, get_next_seq, get_next_output_version

__all__ = [
    # 日志
    "get_logger",
    "setup_logger",
    # 配置
    "load_config",
    "save_config",
    # Phase 1: Agent 自主决策
    "HistoryManager",
    "RetryExecutor",
    "create_retry_executor",
    "AgentContextManager",
    "get_agent_context",
    # Phase 2: 执行效率
    "ExtractionCache",
    "CachedExtractor",
    "CheckpointManager",
    "PipelineExecutor",
    # Base64 编码工具（解决 PowerShell 中文传递问题）
    "decode_base64_text",
    "encode_text_to_base64",
    "get_text_with_b64_fallback",
    "get_replicate_token",
    # 路径和命名管理（NAMING_SPEC v2.0）
    "PathHelper",
    "generate_session_id",
    "get_next_seq",
    "get_next_output_version",
]
