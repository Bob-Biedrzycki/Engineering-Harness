"""Regression coverage for published fabrication numbering and its two audit sources."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from harness.checks import numbering as n

HAS_PUB = False
if n.rp.HAS_PROJECT:
    sys.path.insert(0, str(n.rp.SKID_MODEL))
    try:
        from skidlib import published_numbers as pub
        HAS_PUB = True
    except ImportError:   # a project whose model has no published numbers yet (Hot-Water-Set, 2026-12-11)
        pass
needs_project = unittest.skipUnless(HAS_PUB, "no project model with skidlib/published_numbers.py")
# builds are gitignored: the build these tests read exists only on a machine that made it, never in CI
HAS_BUILD = HAS_PUB and (n.rp.build("revE-fast-005") / "manifest.json").is_file()
needs_build = unittest.skipUnless(HAS_BUILD, "build revE-fast-005 not on this machine (builds are gitignored)")


class NumberingTests(unittest.TestCase):
    def test_sequences(self):
        for values, expected in [
            (["J001", "J002"], []),
            (["J001", "J003"], ["missing J002"]),
            (["J001", "J005"], ["missing J002 through J004"]),
            (["J001", "J001"], ["'J001': duplicate ID (2 occurrences)"]),
        ]:
            with self.subTest(values=values):
                self.assertEqual(n.check_sequence(values, "J", 3), expected)
        for bad in ["J01", "J0001", "J000", "Jx", "X001"]:
            with self.subTest(bad=bad):
                self.assertIn("expected J001", n.check_sequence([bad], "J", 3)[0])

    def test_records(self):
        spool = "L-100-SP01"
        rows = dict(spools=[(spool, "L-100")], welds=[(spool + "-W01", spool)],
                    clamps=[("J001", None), (spool + "-J01", spool)],
                    items=[("FT-101", "instrument"), ("FT-01", "foot")], frame_welds=["FW-001"])
        self.assertEqual(n.check_records(**rows), [])
        for family, extra, expected in [
            ("spools", ("L-100-SP03", "L-100"), "missing L-100-SP02"),
            ("spools", (spool, "L-200"), "duplicate ID"),
            ("items", ("PS-099-HGR", "support"), "missing support stem"),
            ("welds", ("L-200-SP01-W01", "L-200-SP01"), "unknown parent spool"),
            ("clamps", ("L-200-SP01-J01", "L-200-SP01"), "unknown parent spool"),
        ]:
            with self.subTest(extra=extra):
                changed = dict(rows)
                changed[family] = rows[family] + [extra]
                self.assertIn(expected, "\n".join(n.check_records(**changed)))

    @needs_build
    def test_manifest_counts(self):
        build = n.rp.build("revE-fast-005")
        self.assertEqual(n.check_build_files(build), [])
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            for name in ["weld-map.csv", "clamp-schedule.csv", "frame-weld-map.csv"]:
                (dest / name).write_bytes((build / name).read_bytes())
            manifest = json.loads((build / "manifest.json").read_bytes())
            manifest["spools"][0]["welds"] += 1
            manifest["joints"] += 1
            (dest / "manifest.json").write_text(json.dumps(manifest))
            findings = n.check_build_files(dest)
            self.assertEqual(len(findings), 2)
            self.assertIn("weld rows, manifest has", findings[0])
            self.assertIn("global clamp rows, manifest has", findings[1])

    @needs_build
    def test_cli(self):
        args = ["--build", "revE-fast-005"]
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(n.main([]), 0)
            self.assertIn("verified in live model", output.getvalue())
            self.assertEqual(n.main(args), 0)
            self.assertEqual(n.main(["--build", "invalid"]), 3)
            with patch.object(n, "check_build_files", return_value=["missing J001"]):
                self.assertEqual(n.main(args), 1)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            n.main(["--invalid"])
        self.assertEqual(caught.exception.code, 3)

    @needs_project
    def test_simultaneous_references(self):
        refs = pub.PublishedReferences({"J014": "J013", "J015": "J014", "PS-001": "PS-010",
            "PS-002": "PS-011", "PS-005B-HGR": "PS-003B-HGR", "L-100-SP04": "L-100-SP02",
            "L-100-SP04-W01": "L-100-SP02-W03"})
        self.assertEqual(refs("J014 J015 L-100-SP04-W01 L-100-SP04.pc02 PS-005B STR-PS-001 STR-PS-002"),
                         "J013 J014 L-100-SP02-W03 L-100-SP02.pc02 PS-003B STR-PS-001 STR-PS-002")

    @needs_project
    def test_fast_edits_and_close_up(self):
        model = SimpleNamespace(spools=[], inst_spools=[], joints=[], items=["PL-901", "PL-902", "PL-903"])
        seed = pub.close_up_table(model)
        model.items.remove("PL-902")
        self.assertEqual(pub.build_table(model, seed), seed)
        model.items.append("PL-950")
        self.assertEqual(pub.build_table(model, seed), {**seed, "PL-950": "PL-004"})
        self.assertEqual(pub.close_up_table(model), {"PL-901": "PL-001", "PL-903": "PL-002", "PL-950": "PL-003"})
