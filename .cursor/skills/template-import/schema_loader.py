# 委托给 engine
import sys
from pathlib import Path
_root = Path(__file__).resolve().parents[3]  # -> auto_design_v1.1
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
from engine.schema_loader import load_schema
__all__ = ["load_schema"]
