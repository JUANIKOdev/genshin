from __future__ import annotations

import unittest

from eulersave.evidence import Evidence, FileState
from eulersave.report import ResultRow, load_results, summarize, to_json, to_markdown
from eulersave.verdict import Outcome, Verdict


def make_row(case_id: str, verdict: Verdict, state: FileState, hit: bool = True) -> ResultRow:
    return ResultRow(
        case_id=case_id,
        verdict=verdict,
        outcome=Outcome.SUCCESS,
        evidence=Evidence("doc.txt", state, "deadbeef" * 8, 10, "a" * 64, "b" * 64),
        hit=hit,
        injected="kill:P1",
    )


class TestReport(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = [
            make_row("c1", Verdict.PASS_POST_COMMIT_NEW, FileState.NEW),
            make_row("c2", Verdict.FAIL_DURABILITY, FileState.OLD),
            make_row("c3", Verdict.INCONCLUSIVE, FileState.NEW, hit=False),
        ]

    def test_summary(self):
        s = summarize(self.rows)
        self.assertEqual(s.total, 3)
        self.assertEqual(s.passed, 1)
        self.assertEqual(s.failed, 1)
        self.assertEqual(s.inconclusive, 1)
        self.assertEqual(s.decisive, 2)
        self.assertEqual(s.pass_rate, 0.5)

    def test_markdown(self):
        text = to_markdown(self.rows)
        self.assertIn("# EulerSave 可靠性报告", text)
        self.assertIn("c1", text)
        self.assertIn("pass_post_commit_new", text)
        self.assertIn("| 用例 |", text)

    def test_json_roundtrip(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            path.write_text(to_json(self.rows), encoding="utf-8")
            loaded = load_results(path)
        self.assertEqual(len(loaded), 3)
        self.assertIs(loaded[0].verdict, Verdict.PASS_POST_COMMIT_NEW)
        self.assertIs(loaded[1].evidence.state, FileState.OLD)
        self.assertFalse(loaded[2].hit)

    def test_empty(self):
        s = summarize([])
        self.assertEqual(s.total, 0)
        self.assertIsNone(s.pass_rate)


if __name__ == "__main__":
    unittest.main()
