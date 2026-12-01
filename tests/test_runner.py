from __future__ import annotations

import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from eulersave.adapters.base import Adapter, RunResult
from eulersave.case import CaseError, load_case
from eulersave.runner import Runner, RunnerConfig
from eulersave.verdict import Outcome, Verdict

CASE_TEMPLATE = """
id = "fake-kill-p2"
title = "fake adapter"
repeat = 1

[app]
name = "fake"
version = "0"
adapter = "fake"
trigger = "fake"
commit_signal = "api_return"

[target]
path = "doc.txt"
initial_file = "fixtures/doc.A.txt"
new_file = "fixtures/doc.B.txt"

[fault]
type = "kill"
point = "P2"

[env]
os = "test"
fs = "ext4"
mount_opts = "n/a"

[expect]
pre_commit = ["A", "B"]
post_commit = ["B"]
"""

DRIVER = """
import json, os, pathlib, sys
target = pathlib.Path(sys.argv[1])
target.write_bytes(pathlib.Path("new.bin").read_bytes())
log = os.environ.get("EULERSAVE_LOG")
if log and os.environ.get("FAKE_WRITE_LOG") == "1":
    rec = {
        "path": os.environ["EULERSAVE_TARGET"],
        "point": os.environ["EULERSAVE_POINT"],
        "action": "kill",
        "syscall": "write",
    }
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\\n")
sys.exit(0)
"""


class FakeAdapter(Adapter):
    name = "fake"

    def __init__(self, driver: Path) -> None:
        self.driver = driver

    def command(self, case, workdir):
        return [sys.executable, str(self.driver), case.target.path]

    def outcome(self, result: RunResult) -> Outcome:
        return Outcome.SUCCESS if result.returncode == 0 else Outcome.FAILURE


class TestRunner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "fixtures").mkdir()
        (self.root / "fixtures" / "doc.A.txt").write_text("A\n", encoding="utf-8")
        (self.root / "fixtures" / "doc.B.txt").write_text("B\n", encoding="utf-8")
        (self.root / "case.toml").write_text(textwrap.dedent(CASE_TEMPLATE), encoding="utf-8")
        self.driver = self.root / "driver.py"
        self.driver.write_text(textwrap.dedent(DRIVER), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _runner(self) -> Runner:
        return Runner(RunnerConfig(shim=self.root / "libpreload.so", workdir=self.root / "runs"))

    def test_hit_and_commit_passes(self):
        case = load_case(self.root / "case.toml")
        import os

        os.environ["FAKE_WRITE_LOG"] = "1"
        try:
            rows = self._runner().run_case(case, FakeAdapter(self.driver))
        finally:
            os.environ.pop("FAKE_WRITE_LOG", None)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].hit)
        self.assertIs(rows[0].verdict, Verdict.PASS_POST_COMMIT_NEW)

    def test_no_log_is_inconclusive(self):
        case = load_case(self.root / "case.toml")
        rows = self._runner().run_case(case, FakeAdapter(self.driver))
        self.assertFalse(rows[0].hit)
        self.assertIs(rows[0].verdict, Verdict.INCONCLUSIVE)

    def test_power_fault_rejected(self):
        text = (self.root / "case.toml").read_text(encoding="utf-8").replace('type = "kill"', 'type = "power"')
        (self.root / "case.toml").write_text(text, encoding="utf-8")
        case = load_case(self.root / "case.toml")
        with self.assertRaises(CaseError):
            self._runner().run_case(case, FakeAdapter(self.driver))


if __name__ == "__main__":
    unittest.main()
