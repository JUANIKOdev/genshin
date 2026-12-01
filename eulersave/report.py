"""结果汇总与报告渲染。

一条 ResultRow = 一次故障注入的完整档案：用例、注入点、命中与否、
应用侧结局、磁盘事实、最终判定。报告只渲染这些字段，不做二次推断。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .evidence import Evidence, FileState
from .verdict import Outcome, Verdict


@dataclass
class ResultRow:
    case_id: str
    verdict: Verdict
    outcome: Outcome
    evidence: Evidence
    hit: bool
    injected: str
    exit_code: int | None = None
    started_at: str = ""
    duration_ms: int | None = None
    note: str = ""
    log_path: str = ""

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "verdict": self.verdict.value,
            "outcome": self.outcome.value,
            "hit": self.hit,
            "injected": self.injected,
            "exit_code": self.exit_code,
            "started_at": self.started_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duration_ms": self.duration_ms,
            "note": self.note,
            "log_path": self.log_path,
            "evidence": {
                "path": self.evidence.path,
                "state": self.evidence.state.value,
                "actual_sha256": self.evidence.actual_sha256,
                "size": self.evidence.size,
                "old_sha256": self.evidence.old_sha256,
                "new_sha256": self.evidence.new_sha256,
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ResultRow":
        ev = data["evidence"]
        return cls(
            case_id=data["case_id"],
            verdict=Verdict(data["verdict"]),
            outcome=Outcome(data["outcome"]),
            evidence=Evidence(
                path=ev["path"],
                state=FileState(ev["state"]),
                actual_sha256=ev["actual_sha256"],
                size=ev["size"],
                old_sha256=ev["old_sha256"],
                new_sha256=ev["new_sha256"],
            ),
            hit=bool(data.get("hit", True)),
            injected=data.get("injected", ""),
            exit_code=data.get("exit_code"),
            started_at=data.get("started_at", ""),
            duration_ms=data.get("duration_ms"),
            note=data.get("note", ""),
            log_path=data.get("log_path", ""),
        )


@dataclass
class Summary:
    total: int = 0
    passed: int = 0
    failed: int = 0
    inconclusive: int = 0
    by_verdict: dict[str, int] = field(default_factory=dict)

    @property
    def decisive(self) -> int:
        return self.passed + self.failed

    @property
    def pass_rate(self) -> float | None:
        return None if self.decisive == 0 else round(self.passed / self.decisive, 3)


def summarize(rows: list[ResultRow]) -> Summary:
    s = Summary(total=len(rows))
    for row in rows:
        s.by_verdict[row.verdict.value] = s.by_verdict.get(row.verdict.value, 0) + 1
        if row.verdict is Verdict.INCONCLUSIVE:
            s.inconclusive += 1
        elif row.verdict.passed:
            s.passed += 1
        elif row.verdict.failed:
            s.failed += 1
    return s


def to_markdown(rows: list[ResultRow], title: str = "EulerSave 可靠性报告") -> str:
    s = summarize(rows)
    lines = [
        f"# {title}",
        "",
        f"- 用例总数：{s.total}",
        f"- 通过：{s.passed}",
        f"- 失败：{s.failed}",
        f"- 未命中：{s.inconclusive}",
        f"- 通过率（剔除未命中）：{s.pass_rate if s.pass_rate is not None else 'n/a'}",
        "",
        "| 用例 | 注入 | 命中 | 应用结局 | 磁盘状态 | 判定 |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| {case} | {inj} | {hit} | {out} | {state} | {verdict} |".format(
                case=row.case_id,
                inj=row.injected,
                hit="Y" if row.hit else "N",
                out=row.outcome.value,
                state=row.evidence.state.value,
                verdict=row.verdict.value,
            )
        )
    if any(row.note for row in rows):
        lines += ["", "## 备注", ""]
        for row in rows:
            if row.note:
                lines.append(f"- `{row.case_id}`：{row.note}")
    return "\n".join(lines) + "\n"


def to_json(rows: list[ResultRow], indent: int = 2) -> str:
    return json.dumps([row.to_dict() for row in rows], ensure_ascii=False, indent=indent)


def write_json(rows: list[ResultRow], path: str | Path) -> None:
    Path(path).write_text(to_json(rows), encoding="utf-8")


def load_results(path: str | Path) -> list[ResultRow]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [data]
    return [ResultRow.from_dict(item) for item in data]
