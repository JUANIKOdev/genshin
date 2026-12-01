"""用例模型：从 TOML 读入一个用例，并做严格校验。

设计目标：用例是"可复跑的实验记录"，字段缺失或取值非法必须在加载期报错，
不能等到跑完才发现判定规则没定义。
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

FAULT_TYPES = {"kill", "errno", "power"}
FAULT_POINTS = {f"P{i}" for i in range(1, 7)}
STATES = {"A", "B"}


class CaseError(ValueError):
    """用例文件不合法。"""


@dataclass(frozen=True)
class App:
    name: str
    version: str
    adapter: str
    trigger: str
    commit_signal: str


@dataclass(frozen=True)
class Target:
    path: str
    initial_file: str
    new_file: str


@dataclass(frozen=True)
class Fault:
    type: str
    point: str
    errno: str | None = None


@dataclass(frozen=True)
class Env:
    os: str
    fs: str
    mount_opts: str
    cache_mode: str


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    app: App
    target: Target
    fault: Fault
    env: Env
    expect_pre_commit: tuple[str, ...]
    expect_post_commit: tuple[str, ...]
    repeat: int
    source: Path


def _require(table: dict, key: str, ctx: str):
    if key not in table:
        raise CaseError(f"{ctx}: missing key '{key}'")
    return table[key]


def load_case(path: str | Path) -> Case:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CaseError(f"case not found: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise CaseError(f"{path}: invalid TOML: {exc}") from exc

    ctx = str(path)
    app_t = _require(data, "app", ctx)
    tgt_t = _require(data, "target", ctx)
    fault_t = _require(data, "fault", ctx)
    env_t = _require(data, "env", ctx)
    expect_t = _require(data, "expect", ctx)

    fault = Fault(
        type=_require(fault_t, "type", ctx),
        point=_require(fault_t, "point", ctx),
        errno=fault_t.get("errno"),
    )
    if fault.type not in FAULT_TYPES:
        raise CaseError(f"{ctx}: fault.type must be one of {sorted(FAULT_TYPES)}")
    if fault.point not in FAULT_POINTS:
        raise CaseError(f"{ctx}: fault.point must be one of {sorted(FAULT_POINTS)}")
    if fault.type == "errno" and not fault.errno:
        raise CaseError(f"{ctx}: fault.errno required when fault.type='errno'")

    pre = tuple(_require(expect_t, "pre_commit", ctx))
    post = tuple(_require(expect_t, "post_commit", ctx))
    for name, values in (("pre_commit", pre), ("post_commit", post)):
        bad = set(values) - STATES
        if bad:
            raise CaseError(f"{ctx}: expect.{name} has invalid states {sorted(bad)}")

    repeat = int(data.get("repeat", 5))
    if repeat < 1:
        raise CaseError(f"{ctx}: repeat must be >= 1")

    return Case(
        id=_require(data, "id", ctx),
        title=data.get("title", ""),
        app=App(
            name=_require(app_t, "name", ctx),
            version=_require(app_t, "version", ctx),
            adapter=_require(app_t, "adapter", ctx),
            trigger=_require(app_t, "trigger", ctx),
            commit_signal=_require(app_t, "commit_signal", ctx),
        ),
        target=Target(
            path=_require(tgt_t, "path", ctx),
            initial_file=_require(tgt_t, "initial_file", ctx),
            new_file=_require(tgt_t, "new_file", ctx),
        ),
        fault=fault,
        env=Env(
            os=_require(env_t, "os", ctx),
            fs=_require(env_t, "fs", ctx),
            mount_opts=_require(env_t, "mount_opts", ctx),
            cache_mode=env_t.get("cache_mode", "n/a"),
        ),
        expect_pre_commit=pre,
        expect_post_commit=post,
        repeat=repeat,
        source=path,
    )
