from __future__ import annotations

import unittest

from eulersave.evidence import FileState
from eulersave.verdict import Outcome, Verdict, classify


class TestVerdictMatrix(unittest.TestCase):
    """判定表必须逐格写死：这是整个工具的契约。"""

    def test_committed_new_passes(self):
        self.assertIs(
            classify(Outcome.SUCCESS, FileState.NEW),
            Verdict.PASS_POST_COMMIT_NEW,
        )

    def test_committed_old_is_durability_failure(self):
        self.assertIs(
            classify(Outcome.SUCCESS, FileState.OLD),
            Verdict.FAIL_DURABILITY,
        )

    def test_committed_other_is_corruption(self):
        self.assertIs(classify(Outcome.SUCCESS, FileState.OTHER), Verdict.FAIL_CORRUPTION)

    def test_committed_missing_is_loss(self):
        self.assertIs(classify(Outcome.SUCCESS, FileState.MISSING), Verdict.FAIL_LOSS)

    def test_uncommitted_old_passes(self):
        for outcome in (Outcome.FAILURE, Outcome.UNKNOWN):
            with self.subTest(outcome=outcome):
                self.assertIs(classify(outcome, FileState.OLD), Verdict.PASS_PRE_COMMIT_OLD)

    def test_uncommitted_new_passes(self):
        for outcome in (Outcome.FAILURE, Outcome.UNKNOWN):
            with self.subTest(outcome=outcome):
                self.assertIs(classify(outcome, FileState.NEW), Verdict.PASS_PRE_COMMIT_NEW)

    def test_uncommitted_other_fails(self):
        for outcome in (Outcome.FAILURE, Outcome.UNKNOWN):
            with self.subTest(outcome=outcome):
                self.assertIs(classify(outcome, FileState.OTHER), Verdict.FAIL_CORRUPTION)

    def test_uncommitted_missing_fails(self):
        for outcome in (Outcome.FAILURE, Outcome.UNKNOWN):
            with self.subTest(outcome=outcome):
                self.assertIs(classify(outcome, FileState.MISSING), Verdict.FAIL_LOSS)

    def test_miss_is_inconclusive_regardless_of_state(self):
        for state in FileState:
            with self.subTest(state=state):
                self.assertIs(
                    classify(Outcome.SUCCESS, state, hit=False),
                    Verdict.INCONCLUSIVE,
                )

    def test_properties(self):
        self.assertTrue(Verdict.PASS_PRE_COMMIT_OLD.passed)
        self.assertTrue(Verdict.PASS_PRE_COMMIT_NEW.passed)
        self.assertTrue(Verdict.PASS_POST_COMMIT_NEW.passed)
        for v in (Verdict.FAIL_DURABILITY, Verdict.FAIL_CORRUPTION, Verdict.FAIL_LOSS):
            self.assertTrue(v.failed)
            self.assertFalse(v.passed)
        self.assertFalse(Verdict.INCONCLUSIVE.passed)
        self.assertFalse(Verdict.INCONCLUSIVE.failed)


if __name__ == "__main__":
    unittest.main()
