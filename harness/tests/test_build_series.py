"""Unit tests for the one build series (harness/lib/repo_paths.py Build / current_build / build_key, model_build.py
new_build, land, find_build, log_row, zip_earlier_steps; Bob, chat, 2026-11-12 and 2026-12-08).

Every build, fast or full, has a number that is never reused, and its files are kept by kind in the template folders
(BOM/, CAD/04_Piping, CAD/03_Fabricated_Parts/Frame, the model's own folder), each in the build's own folder
rev<X>/<DOC-ID>-<build>/ (Bob, chat, 2026-12-08), never overwritten. Scratch folders
only. Stdlib unittest:

    .\\harness\\tools\\venv\\Scripts\\python.exe -m unittest discover -s harness\\tests -v
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())
sys.path.insert(0, str(REPO / "harness" / "lib"))
import repo_paths as rp  # noqa: E402
import model_build as mb  # noqa: E402


class Scratch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.working = self.root / "03_Working_Design"
        self.home = self.working / "CAD" / "01_Model"
        self.stage = self.root / "_work" / "build-stage"
        for mod, name, value in ((rp, "MODEL_HOME", self.home), (rp, "BUILD_WORKING", self.working),
                                 (rp, "BUILD_STAGE", self.stage), (rp, "MODEL_DOC_ID", "M-1"),
                                 (rp, "BUILD_LOG", self.home / "build-log.md"), (mb, "DOC_ID", "M-1")):
            pt = mock.patch.object(mod, name, value, create=True)
            pt.start()
            self.addCleanup(pt.stop)
        self.saved = os.environ.pop("CPME_BUILD_DIR", None)
        self.addCleanup(lambda: os.environ.__setitem__("CPME_BUILD_DIR", self.saved) if self.saved else None)

    def staged(self, name: str, *files: str) -> rp.Build:
        d = self.stage / name
        (d / "logs").mkdir(parents=True)
        (d / "logs" / "lists.log").write_text("x", encoding="utf-8")
        for f in files:
            (d / f).write_text("x", encoding="utf-8")
        return rp.build(name)

    def make(self, name: str, *files: str) -> rp.Build:
        return mb.land(self.staged(name, *files))


class Names(unittest.TestCase):
    def test_key_orders_letters_then_numbers(self):
        names = ["revAA-full-001", "revB-fast-002", "revA-full-010", "revB-full-001", "first-full-003"]
        self.assertEqual(sorted(names, key=rp.build_key),
                         ["first-full-003", "revA-full-010", "revB-full-001", "revB-fast-002", "revAA-full-001"])

    def test_other_names_are_not_builds(self):
        for n in ("none", "revA", "revA-fast-1", "reva-fast-001", "revA-quick-001", "build-log.md"):
            self.assertIsNone(rp.build_key(n), n)


class Landing(Scratch):
    def test_each_file_is_kept_in_the_folder_for_its_kind(self):
        b = self.staged("revA-full-001", "M-1.step", "M-1.glb", "bom-model.csv", "clamp-schedule.csv",
                        "spool-list.csv", "routing-report.csv", "pipe-support-calc.md", "cut-list-frame.csv",
                        "frame-weld-map.csv", "manifest.json", "iterate-summary.json")
        self.assertEqual(b / "bom-model.csv", self.stage / "revA-full-001" / "bom-model.csv")   # while it is written
        kept = mb.land(b)
        w, pre = self.working, "M-1-revA-full-001"
        self.assertEqual(rp.Build("revA-full-001", "M-1", w, self.home).dir_name, pre)
        mdl = self.home / "revA" / pre                       # the build's own folder, in each template folder
        frame = w / "CAD" / "03_Fabricated_Parts" / "Frame" / "revA" / pre
        want = {"M-1.step": mdl / f"{pre}.step", "M-1.glb": mdl / f"{pre}.glb",
                "manifest.json": mdl / f"{pre}-manifest.json",
                "iterate-summary.json": mdl / f"{pre}-iterate-summary.json",
                "logs": mdl / "logs",
                "bom-model.csv": w / "BOM" / "01_Master_BOM" / "revA" / pre / f"{pre}-bom-model.csv",
                "clamp-schedule.csv": w / "BOM" / "03_Piping_Valves_Fittings" / "revA" / pre / f"{pre}-clamp-schedule.csv",
                "spool-list.csv": w / "CAD" / "04_Piping" / "Spools" / "revA" / pre / f"{pre}-spool-list.csv",
                "routing-report.csv": w / "CAD" / "04_Piping" / "Routes" / "revA" / pre / f"{pre}-routing-report.csv",
                "pipe-support-calc.md": w / "CAD" / "04_Piping" / "Supports" / "revA" / pre / f"{pre}-pipe-support-calc.md",
                "cut-list-frame.csv": frame / f"{pre}-cut-list-frame.csv",
                "frame-weld-map.csv": frame / f"{pre}-frame-weld-map.csv"}
        for name, path in want.items():
            self.assertEqual(kept / name, path, name)
            self.assertTrue(path.exists(), name)
        self.assertTrue((kept / "logs" / "lists.log").is_file())
        self.assertFalse((self.stage / "revA-full-001").exists())
        self.assertEqual(sorted(kept.files()), sorted(want.values()))
        self.assertEqual(rp.build("revA-full-001"), kept)
        # nothing of a build is loose in a rev<X> folder: each holds only build folders
        for d in [self.home / "revA"] + [w / f / "revA" for f in rp.BUILD_FOLDERS]:
            self.assertEqual([p.name for p in d.iterdir()], [pre], d)

    def test_a_loose_file_in_a_rev_folder_is_not_a_build(self):
        (self.home / "revA").mkdir(parents=True)
        (self.home / "revA" / "M-1-revA-fast-004-manifest.json").write_text("{}", encoding="utf-8")
        self.assertEqual(rp.builds(), [])

    def test_a_fast_build_model_keeps_its_name(self):
        kept = self.make("revB-fast-007", "M-1-revB-fast-007.glb", "carried-to-acceptance.md")
        d = self.home / "revB" / "M-1-revB-fast-007"
        self.assertTrue((d / "M-1-revB-fast-007.glb").is_file())
        self.assertTrue((d / "M-1-revB-fast-007-carried-to-acceptance.md").is_file())
        self.assertEqual(kept / "M-1-revB-fast-007.glb", d / "M-1-revB-fast-007.glb")

    def test_a_kept_build_is_read_only_and_never_overwritten(self):
        kept = self.make("revA-full-001", "bom-model.csv")
        for f in (kept / "bom-model.csv", kept / "logs" / "lists.log"):
            with self.assertRaises(PermissionError):
                f.write_text("changed", encoding="utf-8")
        again = self.staged("revA-full-001", "bom-model.csv")
        with self.assertRaises(RuntimeError):
            mb.land(again)
        self.assertTrue((self.stage / "revA-full-001" / "bom-model.csv").is_file())   # nothing moved

    def test_builds_of_another_document_are_not_this_ones(self):
        self.make("revA-full-001", "bom-model.csv")
        other = rp.Build("revA-full-009", "M-10", self.working, self.home)
        (other / "manifest.json").parent.mkdir(parents=True, exist_ok=True)
        (other / "manifest.json").write_text("{}", encoding="utf-8")
        self.assertEqual([b.name for b in rp.builds()], ["revA-full-001"])


class CurrentBuild(Scratch):
    def test_none_when_no_full_build(self):
        self.make("revA-fast-001")
        self.assertEqual(rp.current_build().name, "none")
        self.assertFalse(rp.current_build().exists())
        self.assertFalse((rp.current_build() / "iterate-summary.json").exists())

    def test_latest_full_build_fast_ones_ignored(self):
        self.make("revA-full-002")
        self.make("revA-fast-009")
        want = self.make("revB-full-001")
        self.make("revB-fast-002")
        self.assertEqual(rp.current_build(), want)
        self.assertEqual([b.name for b in rp.builds("fast")], ["revA-fast-009", "revB-fast-002"])

    def test_running_build_is_named_by_the_environment(self):
        self.make("revA-full-002")
        running = self.staged("revA-full-003", "bom-model.csv")
        os.environ["CPME_BUILD_DIR"] = str(self.stage / "revA-full-003")
        self.addCleanup(lambda: os.environ.pop("CPME_BUILD_DIR", None))
        self.assertEqual(rp.current_build().name, "revA-full-003")
        self.assertEqual(rp.current_build() / "bom-model.csv", running / "bom-model.csv")
        self.assertEqual(str(rp.current_build()), str(self.stage / "revA-full-003"))

    def test_a_full_build_still_staged_is_not_the_current_build(self):
        # another session's build in progress, or one that stopped part-way: not finished, so never read
        want = self.make("revA-full-002")
        self.staged("revA-full-003", "bom-model.csv")
        self.assertEqual(rp.current_build(), want)
        self.assertIsNone(rp.current_build().stage)


class Repairs(Scratch):
    """Filing-system repair, 2026-12-08: the paths a full build, an acceptance and a renumbered build take."""

    def test_a_landed_name_goes_to_the_folder_for_its_kind(self):
        kept = self.make("revA-full-001", "spool-list.csv", "M-1.glb")
        self.assertEqual(kept / "M-1-revA-full-001-spool-list.csv", kept / "spool-list.csv")
        self.assertEqual(kept / "M-1-revA-full-001.glb", kept / "M-1.glb")
        self.assertEqual(kept / "M-1-revA-full-001-manifest.json", kept / "manifest.json")

    def test_where_names_a_kept_build_outside_the_repo(self):
        kept = self.make("revA-fast-001", "bom-model.csv")      # the scratch folder is not under the repo
        self.assertTrue(kept.where().endswith("/revA/M-1-revA-fast-001/"), kept.where())
        self.assertIn(str(self.stage / "revA-fast-002"), self.staged("revA-fast-002").where())

    def test_a_build_is_not_a_path(self):
        # a Build is named, never turned into a path: rp.rel(build) and build.mkdir() were the 2026-12-08 crashes
        kept = self.make("revA-fast-001", "bom-model.csv")
        with self.assertRaises(TypeError):
            rp.rel(kept)
        self.assertFalse(hasattr(kept, "mkdir"))
        self.assertEqual(kept.name, "revA-fast-001")

    def test_a_renumbered_build_keeps_its_log_paths_and_model_name(self):
        self.make("revA-fast-001", "bom-model.csv")
        b = self.staged("revA-fast-001", "bom-model.csv", "M-1-revA-fast-001.glb")
        (b.stage / "iterate-summary.json").write_text(
            '{"build": "revA-fast-001", "steps": {"lists": {"log": "x/revA/M-1-revA-fast-001/logs/lists.log"}}}',
            encoding="utf-8")
        (b.stage / "carried-to-acceptance.md").write_text("# Carried to acceptance: revA-fast-001\n", encoding="utf-8")
        kept = mb.keep_build(b)
        self.assertEqual(kept.name, "revA-fast-002")
        text = (kept / "iterate-summary.json").read_text(encoding="utf-8")
        self.assertNotIn("revA-fast-001", text)
        self.assertIn("M-1-revA-fast-002/logs/lists.log", text)
        self.assertEqual((kept / "carried-to-acceptance.md").read_text(encoding="utf-8"),
                         "# Carried to acceptance: revA-fast-002\n")
        self.assertTrue((kept / f"M-1-{kept.name}.glb").is_file())      # what model_iterate --fast prints to view
        self.assertTrue((kept / "logs" / "lists.log").is_file())


class NewBuild(Scratch):
    def test_one_counter_for_both_kinds(self):
        self.assertEqual(mb.new_build("fast", "A").name, "revA-fast-001")
        self.make("revA-fast-001")
        self.make("revA-fast-002")
        self.assertEqual(mb.new_build("full", "A").name, "revA-full-003")
        self.staged("revA-full-003")                       # still being written: its number is taken
        self.assertEqual(mb.new_build("fast", "A").name, "revA-fast-004")

    def test_counter_restarts_after_a_filing(self):
        self.make("revA-full-035")
        new = mb.new_build("fast", "B")
        self.assertEqual((new.name, new.stage), ("revB-fast-001", self.stage / "revB-fast-001"))

    def test_before_the_first_revision(self):
        new = mb.new_build("full", None)
        self.assertEqual(new.name, "first-full-001")
        self.assertEqual(rp.Build(new.name, "M-1", self.working, self.home) / "manifest.json",
                         self.home / "first" / "M-1-first-full-001" / "M-1-first-full-001-manifest.json")

    def test_new_build_is_not_made(self):
        self.make("revA-full-001")
        self.assertFalse(mb.new_build("full", "A").stage.exists())

    def test_find_build(self):
        d = self.make("revA-full-003")
        self.assertEqual(mb.find_build("revA-full-003"), d)
        self.assertIsNone(mb.find_build("revA-full-004"))
        self.assertIsNone(mb.find_build("not-a-build"))


class Log(Scratch):
    def test_rows_under_one_heading_per_day(self):
        mb.log_row("revA-fast-001", "move | the pump", "moved\nit", "int PASS; 80 s")
        mb.log_row("revA-full-002", "", "full build", "int PASS; STEP PASS; 6.1 min")
        text = rp.BUILD_LOG.read_text(encoding="utf-8")
        self.assertEqual(text.count("## "), 1)
        self.assertEqual(text.count(mb.LOG_HEAD), 1)
        self.assertIn("| revA-fast-001 |", text)
        self.assertIn("move / the pump", text)          # a pipe in a cell would break the table
        self.assertIn("moved it", text)
        self.assertIn("| revA-full-002 |", text)


class ZipSteps(Scratch):
    def test_only_the_build_in_hand_keeps_its_step(self):
        a = self.make("revA-full-001", "M-1.step", "bom-model.csv")
        b = self.make("revA-full-004", "M-1.step")
        f = self.make("revA-fast-002", "bom-model.csv")
        self.assertEqual(mb.zip_earlier_steps(b), ["revA-full-001"])
        self.assertFalse((a / "M-1.step").exists())
        with zipfile.ZipFile(a / "M-1.step.zip") as z:
            self.assertEqual(z.namelist(), ["M-1-revA-full-001.step"])
            self.assertEqual(z.read("M-1-revA-full-001.step"), b"x")
        self.assertTrue((a / "bom-model.csv").is_file())
        self.assertTrue((b / "M-1.step").is_file())
        self.assertTrue((f / "bom-model.csv").is_file())
        self.assertEqual(mb.zip_earlier_steps(b), [])     # nothing left to zip
        with self.assertRaises(PermissionError):
            (a / "M-1.step.zip").write_bytes(b"changed")


if __name__ == "__main__":
    unittest.main()
