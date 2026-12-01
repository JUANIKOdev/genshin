"""应用适配器接口。

适配器只回答三个问题：
1. 怎么启动这个应用并触发一次保存；
2. 怎么判断它已经"承诺保存成功"；
3. 它的退出状态对应哪种 Outcome。

其余（注入、取证、判定）由 runner 统一负责。
"""
from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..case import Case
from ..verdict import Outcome


@dataclass
class RunResult:
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool = False


class Adapter(ABC):
    name: str = "base"

    @abstractmethod
    def command(self, case: Case, workdir: Path) -> list[str]:
        """返回要执行的命令行（cwd 固定为 workdir）。"""

    @abstractmethod
    def outcome(self, result: RunResult) -> Outcome:
        """把进程结局映射成 Apply 侧承诺状态。"""

    def check(self) -> str | None:
        """返回 None 表示可用，否则返回不可用原因。"""
        return None

    def run(self, case: Case, workdir: Path, env: dict[str, str], timeout: float = 120.0) -> RunResult:
        cmd = self.command(case, workdir)
        try:
            proc = subprocess.run(
                cmd,
                cwd=workdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            return RunResult(proc.returncode, proc.stdout, proc.stderr)
        except subprocess.TimeoutExpired as exc:
            return RunResult(
                None,
                (exc.stdout or b"").decode("utf-8", "ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
                (exc.stderr or b"").decode("utf-8", "ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
                timed_out=True,
            )


class MissingBinaryError(RuntimeError):
    pass
