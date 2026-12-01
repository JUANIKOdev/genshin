"""校准集适配器：驱动 calibrations/ 下的参考实现。

参考实现约定：
    <binary> --target <path> --new <path>
正常退出 0 表示"已承诺保存成功"。
"""
from __future__ import annotations

from pathlib import Path

from ..case import Case
from ..verdict import Outcome
from .base import Adapter, RunResult


class CalibrationAdapter(Adapter):
    name = "calibration"

    def __init__(self, binary: str = "G1", bin_dir: str | Path = "calibrations/bin") -> None:
        self.binary = binary
        self.bin_dir = Path(bin_dir)

    def _path(self) -> Path:
        return self.bin_dir / self.binary

    def command(self, case: Case, workdir: Path) -> list[str]:
        return [
            str(self._path().resolve()),
            "--target", case.target.path,
            "--new", str((workdir / "new.bin").resolve()),
        ]

    def outcome(self, result: RunResult) -> Outcome:
        if result.timed_out:
            return Outcome.UNKNOWN
        if result.returncode == 0:
            return Outcome.SUCCESS
        if result.returncode is not None and result.returncode < 0:
            return Outcome.UNKNOWN
        return Outcome.FAILURE

    def check(self) -> str | None:
        if not self._path().exists():
            return f"calibration binary missing: {self._path()}"
        return None
