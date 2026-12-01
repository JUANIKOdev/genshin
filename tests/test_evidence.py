from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eulersave.evidence import FileState, classify_file, sha256_file

OLD = b"old content A\n"
NEW = b"new content B\n"


class TestEvidence(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.old = self.dir / "old.bin"
        self.new = self.dir / "new.bin"
        self.old.write_bytes(OLD)
        self.new.write_bytes(NEW)
        self.old_sha = sha256_file(self.old)
        self.new_sha = sha256_file(self.new)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_old_state(self):
        ev = classify_file(self.old, self.old_sha, self.new_sha)
        self.assertIs(ev.state, FileState.OLD)
        self.assertEqual(ev.size, len(OLD))

    def test_new_state(self):
        ev = classify_file(self.new, self.old_sha, self.new_sha)
        self.assertIs(ev.state, FileState.NEW)

    def test_other_state(self):
        broken = self.dir / "broken.bin"
        broken.write_bytes(OLD[:5] + b"garbage")
        ev = classify_file(broken, self.old_sha, self.new_sha)
        self.assertIs(ev.state, FileState.OTHER)

    def test_empty_file_is_other(self):
        empty = self.dir / "empty.bin"
        empty.write_bytes(b"")
        ev = classify_file(empty, self.old_sha, self.new_sha)
        self.assertIs(ev.state, FileState.OTHER)

    def test_missing(self):
        ev = classify_file(self.dir / "nope.bin", self.old_sha, self.new_sha)
        self.assertIs(ev.state, FileState.MISSING)
        self.assertIsNone(ev.actual_sha256)

    def test_hash_is_stable(self):
        self.assertEqual(sha256_file(self.old), sha256_file(self.old))


if __name__ == "__main__":
    unittest.main()
