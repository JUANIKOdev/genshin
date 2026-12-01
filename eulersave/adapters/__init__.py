"""内置适配器。"""

from .base import Adapter, MissingBinaryError, RunResult
from .calibration import CalibrationAdapter
from .vim import VimAdapter

ADAPTERS = {
    "vim": VimAdapter,
    "calibration": CalibrationAdapter,
}

__all__ = ["Adapter", "RunResult", "MissingBinaryError", "VimAdapter", "CalibrationAdapter", "ADAPTERS"]
