"""命令行入口。

    python -m eulersave.cli run    --case <toml> --shim <so> --workdir <dir>
    python -m eulersave.cli replay --case <toml> --result <json>
    python -m eulersave.cli report --results <json...> --out <md>
    python -m eulersave.cli check  --case <toml>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import ADAPTERS, CalibrationAdapter
from .case import CaseError, load_case
from .evidence import classify_file
from .report import ResultRow, load_results, to_markdown
from .runner import Runner, RunnerConfig, exit_code_for
from .verdict import Verdict, classify


def _load_adapter(name: str, binary: str, bin_dir: str):
    if name == "calibration":
        return CalibrationAdapter(binary=binary, bin_dir=bin_dir)
    cls = ADAPTERS.get(name)
    if cls is None:
        raise SystemExit(f"unknown adapter: {name}")
    return cls()


def cmd_run(args: argparse.Namespace) -> int:
    case = load_case(args.case)
    adapter = _load_adapter(args.adapter or case.app.adapter, args.binary, args.bin_dir)
    runner = Runner(RunnerConfig(shim=Path(args.shim), workdir=Path(args.workdir), timeout=args.timeout))
    rows = runner.run_case(case, adapter)
    print(to_markdown(rows, title=f"EulerSave · {case.id}"))
    return exit_code_for(rows)


def cmd_replay(args: argparse.Namespace) -> int:
    """离线复算：给定用例与一次结果，重新走一遍判定，用于评委复核。"""
    case = load_case(args.case)
    rows = load_results(args.result)
    recomputed = []
    for row in rows:
        verdict = classify(row.outcome, row.evidence.state, hit=row.hit)
        recomputed.append(
            ResultRow(
                case_id=row.case_id,
                verdict=verdict,
                outcome=row.outcome,
                evidence=row.evidence,
                hit=row.hit,
                injected=row.injected,
                exit_code=row.exit_code,
                started_at=row.started_at,
                duration_ms=row.duration_ms,
                note=row.note,
                log_path=row.log_path,
            )
        )
        flag = "OK" if verdict == row.verdict else "MISMATCH"
        print(f"{row.case_id}: recorded={row.verdict.value} recomputed={verdict.value} {flag}")
        if verdict != row.verdict:
            return 1
    print(f"replayed {len(recomputed)} row(s) for case {case.id}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    rows: list[ResultRow] = []
    for path in args.results:
        rows.extend(load_results(path))
    text = to_markdown(rows)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"report written: {args.out}")
    else:
        print(text)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    case = load_case(args.case)
    fixtures = case.source.parent
    missing = [
        str(p)
        for p in (fixtures / case.target.initial_file, fixtures / case.target.new_file)
        if not p.exists()
    ]
    if missing:
        for m in missing:
            print(f"missing fixture: {m}")
        return 1
    print(f"{case.id}: ok (fault={case.fault.type} point={case.fault.point} repeat={case.repeat})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="eulersave", description="文件保存可靠性测试工具")
    sub = ap.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="执行一个用例")
    run.add_argument("--case", required=True)
    run.add_argument("--shim", default="build/libpreload.so")
    run.add_argument("--workdir", default=".eulersave-runs")
    run.add_argument("--adapter", default="")
    run.add_argument("--binary", default="G1")
    run.add_argument("--bin-dir", default="calibrations/bin")
    run.add_argument("--timeout", type=float, default=120.0)
    run.set_defaults(func=cmd_run)

    replay = sub.add_parser("replay", help="用记录的证据离线复算判定")
    replay.add_argument("--case", required=True)
    replay.add_argument("--result", required=True)
    replay.set_defaults(func=cmd_replay)

    report = sub.add_parser("report", help="汇总多份结果为 Markdown")
    report.add_argument("--results", nargs="+", required=True)
    report.add_argument("--out", default="")
    report.set_defaults(func=cmd_report)

    check = sub.add_parser("check", help="校验用例与 fixtures")
    check.add_argument("--case", required=True)
    check.set_defaults(func=cmd_check)

    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except CaseError as exc:
        print(f"case error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
