from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eulersave.case import CaseError, load_case

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "cases" / "example" / "vim-kill-p5.toml"


class TestLoadExample(unittest.TestCase):
    def test_example_case(self):
        case = load_case(EXAMPLE)
        self.assertEqual(case.id, "vim-kill-p5")
        self.assertEqual(case.fault.type, "kill")
        self.assertEqual(case.fault.point, "P5")
        self.assertEqual(case.app.name, "vim")
        self.assertEqual(case.expect_pre_commit, ("A", "B"))
        self.assertEqual(case.expect_post_commit, ("B",))
        self.assertEqual(case.repeat, 5)
        self.assertEqual(case.env.fs, "ext4")


class TestValidation(unittest.TestCase):
    def _write(self, text: str) -> Path:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False, encoding="utf-8")
        tmp.write(text)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return Path(tmp.name)

    def _base(self, **overrides) -> str:
        fault = {"type": '"kill"', "point": '"P1"'}
        fault.update(overrides.get("fault", {}))
        return f"""
id = "t1"
[app]
name = "x"
version = "1"
adapter = "fake"
trigger = "x"
commit_signal = "api_return"
[target]
path = "doc.txt"
initial_file = "a"
new_file = "b"
[fault]
type = {fault["type"]}
point = {fault["point"]}
[env]
os = "openEuler"
fs = "ext4"
mount_opts = "data=ordered"
[expect]
pre_commit = ["A", "B"]
post_commit = ["B"]
"""

    def test_ok(self):
        case = load_case(self._write(self._base()))
        self.assertEqual(case.id, "t1")
        self.assertEqual(case.repeat, 5)

    def test_missing_app(self):
        with self.assertRaises(CaseError):
            load_case(self._write('[id]\nx = 1\n'))

    def test_bad_point(self):
        with self.assertRaises(CaseError):
            load_case(self._write(self._base(fault={"point": '"P9"'})))

    def test_bad_fault_type(self):
        with self.assertRaises(CaseError):
            load_case(self._write(self._base(fault={"type": '"explode"'})))

    def test_errno_requires_code(self):
        text = self._base(fault={"type": '"errno"'})
        with self.assertRaises(CaseError):
            load_case(self._write(text))

    def test_bad_expect_state(self):
        text = self._base().replace('pre_commit = ["A", "B"]', 'pre_commit = ["C"]')
        with self.assertRaises(CaseError):
            load_case(self._write(text))


if __name__ == "__main__":
    unittest.main()
