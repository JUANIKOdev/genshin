"""证据采集：恢复后目标文件到底是什么。

判定只认逐字节事实：旧版哈希、新版哈希、其它、不存在。
不看日志、不看退出码、不信应用自述。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileState(str, Enum):
    OLD = "A"        # 旧版完整
    NEW = "B"        # 新版完整
    OTHER = "OTHER"  # 既不是 A 也不是 B：半截、错乱、被截断
    MISSING = "MISSING"


@dataclass(frozen=True)
class Evidence:
    path: str
    state: FileState
    actual_sha256: str | None
    size: int | None
    old_sha256: str
    new_sha256: str

    @property
    def detail(self) -> str:
        if self.state is FileState.MISSING:
            return "file missing"
        return f"{self.state.value} sha={self.actual_sha256[:12]} size={self.size}"


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def classify_file(path: str | Path, old_sha: str, new_sha: str) -> Evidence:
    target = Path(path)
    if not target.exists():
        return Evidence(str(target), FileState.MISSING, None, None, old_sha, new_sha)

    actual = sha256_file(target)
    size = target.stat().st_size
    if actual == old_sha:
        state = FileState.OLD
    elif actual == new_sha:
        state = FileState.NEW
    else:
        state = FileState.OTHER
    return Evidence(str(target), state, actual, size, old_sha, new_sha)
