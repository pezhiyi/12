# 委托给 engine
import sys
from pathlib import Path
_root = Path(__file__).resolve().parents[3]
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
from engine.template_import_orchestrator import run_import
__all__ = ["run_import"]
