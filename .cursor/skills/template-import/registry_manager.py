# 委托给 engine
import sys
from pathlib import Path
_root = Path(__file__).resolve().parents[3]
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
from engine.registry_manager import (
    get_registry,
    get_template_entry,
    register_template,
    unregister_template,
    list_registered_templates,
)
__all__ = [
    "get_registry",
    "get_template_entry",
    "register_template",
    "unregister_template",
    "list_registered_templates",
]
