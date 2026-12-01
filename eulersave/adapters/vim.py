"""vim 适配器：headless 打开文件、追加一行、wq 保存。

vim 的 'wq' 返回 0 视为"已承诺保存成功"；被 SIGKILL 杀死则视为未承诺。
"""
from __future__ import annotations

import shutil
from pathlib import Path

from ..case import Case
from ..verdict import Outcome
from .base import Adapter, RunResult


class VimAdapter(Adapter):
    name = "vim"

    def command(self, case: Case, workdir: Path) -> list[str]:
        target = case.target.path
        return [
            "vim",
            "-Nu", "NONE",
            "-n",
            "-es",
            target,
            "-c", "normal! G",
            "-c", "normal! oEulerSave",
            "-c", "wq",
        ]

    def outcome(self, result: RunResult) -> Outcome:
        if result.timed_out:
            return Outcome.UNKNOWN
        if result.returncode == 0:
            return Outcome.SUCCESS
        if result.returncode is not None and result.returncode < 0:
            # 被信号杀死（注入命中）
            return Outcome.UNKNOWN
        return Outcome.FAILURE

    def check(self) -> str | None:
        if shutil.which("vim") is None:
            return "vim not found in PATH"
        return None
