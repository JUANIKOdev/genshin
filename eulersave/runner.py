"""Runner：把一次用例变成一份可复核的结果。

职责边界：
- 准备干净工作目录（旧版 A 放到目标路径）；
- 设置 LD_PRELOAD 与注入参数；
- 启动应用适配器、收集退出状态；
- 读 shim 日志判断"故障是否命中目标保存路径"；
- 取证 + 判定 + 落盘。
"""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .adapters.base import Adapter
from .case import Case, CaseError
from .evidence import classify_file, sha256_file
from .report import ResultRow, write_json
from .verdict import Outcome, Verdict, classify


@dataclass
class RunnerConfig:
    shim: Path
    workdir: Path
    timeout: float = 120.0
    keep_runs: bool = True


class Runner:
    def __init__(self, config: RunnerConfig) -> None:
        self.config = config
        self.config.workdir.mkdir(parents=True, exist_ok=True)

    # ---------- 对外 ----------
    def run_case(self, case: Case, adapter: Adapter) -> list[ResultRow]:
        if case.fault.type == "power":
            raise CaseError(
                f"{case.source}: power-loss cases require the vm harness; "
                "run them with `eulersave.vm` (not part of this milestone)"
            )
        reason = adapter.check()
        if reason:
            raise CaseError(f"{case.source}: adapter '{adapter.name}' unavailable: {reason}")

        rows: list[ResultRow] = []
        for i in range(case.repeat):
            rows.append(self._run_once(case, adapter, i))
        return rows

    # ---------- 单次 ----------
    def _run_once(self, case: Case, adapter: Adapter, index: int) -> ResultRow:
        run_dir = self.config.workdir / f"{case.id}.{index:02d}"
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True)

        fixtures = case.source.parent
        initial = fixtures / case.target.initial_file
        updated = fixtures / case.target.new_file

        target = run_dir / case.target.path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(initial, target)
        shutil.copyfile(updated, run_dir / "new.bin")

        old_sha = sha256_file(initial)
        new_sha = sha256_file(updated)

        log_path = run_dir / "shim.jsonl"
        env = os.environ.copy()
        env.update(
            {
                "LD_PRELOAD": str(self.config.shim.resolve()),
                "EULERSAVE_TARGET": str(target.resolve()),
                "EULERSAVE_POINT": case.fault.point,
                "EULERSAVE_ACTION": "kill" if case.fault.type == "kill" else "errno",
                "EULERSAVE_ERRNO": (case.fault.errno or "ENOSPC"),
                "EULERSAVE_LOG": str(log_path),
                "EULERSAVE_CASE": case.id,
            }
        )

        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        t0 = time.perf_counter()
        result = adapter.run(case, run_dir, env, timeout=self.config.timeout)
        duration_ms = int((time.perf_counter() - t0) * 1000)

        records = self._read_log(log_path)
        hit = self._hit(case, target, records)

        outcome = adapter.outcome(result)
        if hit and result.returncode is not None and result.returncode < 0:
            outcome = Outcome.UNKNOWN

        evidence = classify_file(target, old_sha, new_sha)
        verdict = classify(outcome, evidence.state, hit=hit)

        note = ""
        if not hit:
            note = "注入未命中目标路径，结果不计入通过率"
        elif result.timed_out:
            note = "应用超时"

        row = ResultRow(
            case_id=case.id,
            verdict=verdict,
            outcome=outcome,
            evidence=evidence,
            hit=hit,
            injected=f"{case.fault.type}:{case.fault.point}",
            exit_code=result.returncode,
            started_at=started,
            duration_ms=duration_ms,
            note=note,
            log_path=str(log_path),
        )
        write_json([row], run_dir / "result.json")
        return row

    # ---------- 工具 ----------
    @staticmethod
    def _read_log(path: Path) -> list[dict]:
        if not path.exists():
            return []
        records: list[dict] = []
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return records

    @staticmethod
    def _hit(case: Case, target: Path, records: list[dict]) -> bool:
        want = str(target.resolve())
        for rec in records:
            path = rec.get("path")
            if not path:
                continue
            try:
                same = str(Path(path).resolve()) == want
            except OSError:
                same = path == want
            if same and rec.get("point") == case.fault.point:
                return True
        return False


def exit_code_for(rows: list[ResultRow]) -> int:
    """0 = 全部通过；1 = 有失败；2 = 有未命中。"""
    if any(r.verdict.failed for r in rows):
        return 1
    if any(r.verdict is Verdict.INCONCLUSIVE for r in rows):
        return 2
    return 0
