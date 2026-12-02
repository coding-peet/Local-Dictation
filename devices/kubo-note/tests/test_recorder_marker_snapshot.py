"""Offline regression tests for the read-only recorder diagnostic."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from recorder_marker_snapshot import MAX_SEQUENCE, NAMES, summarize

NOTE = (1 << 30) | (10 << 10) | 1


class MarkerSnapshotTests(unittest.TestCase):
    def result(self, layout, claim=None):
        files = dict.fromkeys(NAMES, "missing")
        files["layout"] = layout
        if claim is not None:
            files["claim"] = claim
        return summarize(files, NOTE)

    def test_persisted_layout_bounds_and_exact_length(self):
        for value in (0, MAX_SEQUENCE + 1, 0xFFFFFFFF):
            with self.subTest(value=value):
                result = self.result(value.to_bytes(4, "little"))
                self.assertIsNone(result["archive"])
                self.assertIsNone(result["delivery"])
        for value in (b"", b"\x01", b"\x01\x00\x00\x00\x00", "missing", "error"):
            self.assertIsNone(self.result(value)["archive"])
        for first, expected in ((1, "recordings"), (10, "recordings"), (11, "notes"), (MAX_SEQUENCE, "notes")):
            self.assertEqual(self.result(first.to_bytes(4, "little"))["archive"], expected)

    def test_claim_digest_and_owner_are_parsed_separately(self):
        digest = b"a" * 64
        valid = self.result("missing", digest + b"." + b"b" * 32)["claim"]
        self.assertTrue(valid["valid"])
        self.assertEqual(valid["digest"], digest.decode())
        self.assertTrue(self.result("missing", digest)["claim"]["valid"])
        self.assertFalse(self.result("missing", digest + b"." + b"b" * 31)["claim"]["valid"])
