"""Unit tests for harness/lib/accepted_findings.py: a project's accepted findings, read by the checks.

Bob, chat, 2026-11-10: accepted findings go in a per-project file the master's checks read. Scratch files only; the
active project's own file is checked for faults when there is one. Stdlib unittest only:

    .\\harness\\tools\\venv\\Scripts\\python.exe -m unittest discover -s harness\\tests -v
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())
sys.path.insert(0, str(REPO / "harness" / "lib"))
import accepted_findings as AF  # noqa: E402

GOOD = """interference:
  - between: [TK-A, TK-B]
    record: "tanks butt (Bob, chat, test)"
pipe_supports:
  accepted:
    "held XV-T out": "carried by the next line (Bob, chat, test)"
    "span hanger on L-T-SP01.pc02 | TK-T.N1": "nothing to land on (Bob, chat, test)"
"""


def scratch(text: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix="accepted-"))
    p = d / AF.NAME
    p.write_text(text, encoding="utf-8")
    return p


class Load(unittest.TestCase):
    def test_missing_file_accepts_nothing(self):
        d = AF.load(Path(tempfile.mkdtemp(prefix="accepted-")) / AF.NAME)
        self.assertEqual(d, {})
        self.assertEqual(AF.interference_pairs(d), {})
        self.assertEqual(AF.pipe_supports(d), {})

    def test_good_file(self):
        d = AF.load(scratch(GOOD))
        self.assertEqual(AF.interference_pairs(d), {frozenset({"TK-A", "TK-B"}): "tanks butt (Bob, chat, test)"})
        ps = AF.pipe_supports(d)
        self.assertEqual(sorted(ps), ["held XV-T out", "span hanger on L-T-SP01.pc02 | TK-T.N1"])
        self.assertIn("next line", ps["held XV-T out"])

    def test_faults_are_refused(self):
        for text, part in (("- a list\n", "not a mapping"),
                           ("sanitary: {}\n", "unknown section"),
                           ("interference:\n  - between: [TK-A]\n    record: x\n", "two owner names"),
                           ("interference:\n  - between: [TK-A, TK-B]\n", "no record"),
                           ("pipe_supports:\n  accepted:\n    \"held XV-T out\": \"\"\n", "no record"),
                           ("pipe_supports:\n  accepted:\n    \"XV-T\": \"x\"\n", "not a finding id"),
                           ("pipe_supports:\n  accepted: [a]\n", "not a mapping"),
                           # the keys of the support rule withdrawn 2026-12-02 are refused, not read
                           ("pipe_supports:\n  named:\n    STR-T: \"x\"\n", "unknown key"),
                           ("pipe_supports:\n  zone: {components: [FT-T], record: x}\n", "unknown key"),
                           ("interference: [\n", "could not be read")):
            with self.assertRaises(ValueError) as cm:
                AF.load(scratch(text))
            self.assertIn(part, str(cm.exception), text)

    def test_the_projects_own_file_has_no_fault(self):
        """The checks read the active project's file at import; a fault there makes them exit 3."""
        p = AF.path()
        if p is None or not p.is_file():
            self.skipTest("the project has no accepted-findings.yaml")
        AF.load(p)      # raises on a fault


if __name__ == "__main__":
    unittest.main()
