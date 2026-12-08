"""Tests of the repo_paths names for the plan set and working locations (REVW-001, 2026-11-23): each resolves under
the level it belongs to, and the four names that pointed at folders that never existed are gone (F-061).

    .\\harness\\tools\\venv\\Scripts\\python.exe -m unittest harness.tests.test_repo_paths_work_names -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())
sys.path.insert(0, str(REPO / "harness" / "lib"))
import repo_paths as rp  # noqa: E402


class TypicalLevel(unittest.TestCase):
    def test_fast_drawings(self):
        d6 = rp.TYPICAL_WORKING / "CAD" / "06_Drawings"
        self.assertEqual(rp.drawings_working("typical"), d6)
        for doc, kind in (("CIP-TYP-GA-001", "General_Arrangement"), ("CIP-TYP-FRM-001", "Frame"),
                          ("CIP-TYP-PSP-001", "Frame"), ("CIP-TYP-TNK-001", "Tanks"),
                          ("CIP-TYP-SPL-001", "Piping_Spools"), ("CIP-TYP-ISO-001", "Piping_Spools"),
                          ("CIP-TYP-DET-001", "Assembly_Installation"), ("CIP-TYP-PLAN-SET", "Assembly_Installation")):
            self.assertEqual(rp.fast_drawings("typical", doc), d6 / kind, doc)
        self.assertEqual(len(rp.fast_drawing_roots("typical")), 5)

    def test_plan_set_sheets(self):
        self.assertEqual(rp.plan_set_sheets("typical"), rp.JOB_WORK / "plan-set-sheets")

    def test_plan_set_work(self):
        self.assertEqual(rp.PLAN_SET_WORK, rp.TYPICAL / "_work" / "plan-set")

    def test_bad_level(self):
        with self.assertRaises(ValueError):
            rp.fast_drawings("job", "X-GA-001")

    def test_removed_names(self):
        for name in ("JOB_PRESENTATIONS", "JOB_LISTS", "JOB_REGISTERS", "JOB_MODELS_WORK"):
            self.assertFalse(hasattr(rp, name), name)


class ProjectLevel(unittest.TestCase):
    def test_project_names(self):
        if not rp.HAS_PROJECT:
            with self.assertRaises(rp.NoProjectError):
                rp.fast_drawings("project", "X-GA-001")
            with self.assertRaises(rp.NoProjectError):
                rp.ACCEPT_WORK  # noqa: B018
            return
        self.assertEqual(rp.fast_drawings("project", "X-TNK-001"), rp.CAD / "06_Drawings" / "Tanks")
        self.assertEqual(rp.MODEL_HOME, rp.CAD / rp.MODEL_FOLDER)
        self.assertEqual(rp.PREVIEW, rp.WORK / "preview")
        self.assertEqual(rp.PID_FAST_EDITS, rp.WORKING / "PID" / "01_Native")
        for gone in ("EXPORTS", "BUILDS", "BUILDS_ROOT", "FAST_BUILDS", "JOB_MODELS_BUILDS"):
            self.assertFalse(hasattr(rp, gone), gone)
        self.assertEqual(rp.plan_set_sheets("project"), rp.WORK / "plan-set-sheets")
        self.assertEqual(rp.ACCEPT_WORK, rp.PROJECT / "_work" / "accept")
        self.assertEqual(rp.WELD_BEAD_CACHE, rp.PROJECT / "_work" / "weld-bead-cache")


if __name__ == "__main__":
    unittest.main()
