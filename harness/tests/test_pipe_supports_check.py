"""Unit tests for harness/checks/pipe_supports.py (STR-PS-002, the three tests; scope and weights).

Synthetic line built with the skidlib LineWalker (the records the skid model uses): TIE (x 0) > 30 in tube >
in-line instrument FT-T as one 20 in span (x 30..50) > a tube (30 in unless the case says) > end. FT-T is made a
placed instrument spool part with a straight-run tube L-T-SP02.pc02 at x 33..47 (as build_inst_spools records it).
The network and three-test cases need the project's skidlib and are skipped while the project has no model source;
the rule reader (both layouts, service class scope, approximate weights), the weight reader and the not-checked exit
always run. Stdlib unittest only:

    .\\harness\\tools\\venv\\Scripts\\python.exe -m unittest discover -s harness\\tests -v
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())
sys.path.insert(0, str(REPO / "harness" / "lib"))
sys.path.insert(0, str(REPO / "harness" / "checks"))
import repo_paths as rp  # noqa: E402

if rp.HAS_PROJECT:
    sys.path.insert(0, str(rp.SKID_MODEL))
import pipe_supports as PS  # noqa: E402

try:
    from skidlib.model import Item, Model, Piece, Spool  # noqa: E402
    SKIDLIB = True
except ImportError:      # no model source on this project yet
    SKIDLIB = False
needs_skidlib = unittest.skipUnless(SKIDLIB, "no skidlib (no project or no model source yet)")

RULES = {"min_slope_in_per_ft": 0.125, "walls": {2.0: 0.065}, "tube_spec": "ASTM A270 S2", "grade": "316L"}
W_FT = 10.0   # a recorded weight for the synthetic FT-T (test value, not a design value)
# STR-PS-002 values for the synthetic line (test values in the rule's own keys)
R = {"max_span_in": 84, "max_held_one_side_in": 42, "max_from_pump_in": 24, "max_load_per_hanger_lb": 50,
     "min_clear_of_joint_in": 1.0, "by_od": {}}


def hanger(m, n, x, role):
    """PS-nnn support member with its role, and its PS-nnn-HGR hanger centred on the line at x."""
    rod = Item(key=f"PS-{n:03d}", tag=f"PS-{n:03d}", kind="support", source="test",
               member={"role": f"{role}, support tube", "length": 10.0})
    m.add_item(rod)
    m.add_item(Item(key=f"PS-{n:03d}-HGR", tag=rod.key, kind="support", source="test",
                    step={"plane_origin": (x, 0.0, 0.0)}))


def build(hanger_on_spool=True, tail=30.0):
    m = Model(RULES)
    w = m.walker("L-T", 2.0)
    w.start((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), "TIE-T")
    w.fwd(30.0)
    it = w.comp("FT-T", "plain", 20.0)
    w.fwd(tail)
    w.end("TIE-END")
    it.kind = "instrument"
    sp = Spool("L-T-SP02", "L-T", 2.0, 0.065, "test")
    sp.pieces.append(Piece("L-T-SP02.pc02", "L-T-SP02", "L-T", "tube", 2.0, {"p0": (33.0, 0.0, 0.0), "p1": (47.0, 0.0, 0.0)},
                           14.0))
    sp.inst_tag = "FT-T"
    m.inst_spools = [sp]
    if hanger_on_spool:
        hanger(m, 1, 40.0, "L-T FT-T upstream straight-run support")
    return m


def comp_eids(comps, key):
    return next(e for k, e in comps if k == key)


def evaluation(m, clamped=(True, True)):
    net, comps, point_loads, tube_hangers = PS.build_net(m, {"L-T"})
    return PS.Evaluation(net, comps, point_loads, tube_hangers, R, {"L-T": 2.0}, {"FT-T": clamped})


class WeightsBase(unittest.TestCase):
    def setUp(self):
        for name, val in (("WEIGHTS", {"FT-T": (W_FT, "test record")}), ("APPROX", {"tag": {}, "prefix": {}})):
            p = mock.patch.object(PS, name, val)
            p.start()
            self.addCleanup(p.stop)


@needs_skidlib
class InstrumentSpoolHanger(WeightsBase):
    def test_hanger_on_spool_tube_is_a_support(self):
        m = build()
        net, comps, _, tube_hangers = PS.build_net(m, {"L-T"})
        sup = {net.label[k] for k, v in net.kind.items() if v == "support"}
        self.assertIn("PS-001-HGR", sup)
        eids = comp_eids(comps, "FT-T")
        self.assertEqual(len(eids), 2)                                       # split at the hanger
        self.assertAlmostEqual(sum(net.edges[e]["len"] for e in eids), 20.0, places=6)
        self.assertAlmostEqual(sum(net.edges[e]["w"] for e in eids), W_FT, places=6)   # weight kept whole
        (s_, L, hk), = tube_hangers["L-T-SP02.pc02"]                         # its place on the spool tube is kept
        self.assertEqual(hk, "PS-001-HGR")
        self.assertAlmostEqual(s_, 7.0, places=6)
        self.assertAlmostEqual(L, 14.0, places=6)
        a = net.edges[eids[0]]["a"]                                          # in face (x 30) to the hanger: 10 in
        (node, d), = net.nearest_supports(a, n=1)
        self.assertEqual(net.label[node], "PS-001-HGR")
        self.assertAlmostEqual(d, 10.0, places=2)

    def test_no_hanger_keeps_one_span(self):
        m = build(hanger_on_spool=False)
        net, comps, _, tube_hangers = PS.build_net(m, {"L-T"})
        self.assertEqual(len(comp_eids(comps, "FT-T")), 1)
        self.assertNotIn("L-T-SP02.pc02", tube_hangers)
        self.assertFalse([k for k, v in net.kind.items() if v == "support"])

    def test_hanger_on_pipe_tube(self):
        m = build(hanger_on_spool=False)
        hanger(m, 2, 15.0, "L-T pipe support")
        net, comps, _, tube_hangers = PS.build_net(m, {"L-T"})
        self.assertEqual(len(comp_eids(comps, "FT-T")), 1)
        self.assertEqual([h for _, _, h in sum(tube_hangers.values(), [])], ["PS-002-HGR"])

    def test_no_weight_is_not_checked_and_carries_nothing(self):
        with mock.patch.object(PS, "WEIGHTS", {}):
            net, comps, _, _ = PS.build_net(build(), {"L-T"})
        self.assertEqual(net.no_weight, ["FT-T"])
        self.assertEqual(net.approx, {})
        self.assertEqual(sum(net.edges[e]["w"] for e in comp_eids(comps, "FT-T")), 0.0)

    def test_approximate_weight_is_used_and_listed(self):
        with mock.patch.object(PS, "WEIGHTS", {}), mock.patch.object(PS, "APPROX", {"tag": {}, "prefix": {"FT": 6.0}}):
            net, comps, _, _ = PS.build_net(build(), {"L-T"})
        self.assertEqual(net.no_weight, [])
        self.assertEqual(net.approx, {"FT-T": 6.0})
        self.assertAlmostEqual(sum(net.edges[e]["w"] for e in comp_eids(comps, "FT-T")), 6.0, places=6)


@needs_skidlib
class ThreeTests(WeightsBase):
    """STR-PS-002: span, held from one side, load; and which hangers no test needs."""

    def test_two_hangers_meet_every_test(self):
        m = build(hanger_on_spool=False)
        hanger(m, 1, 15.0, "L-T support")
        hanger(m, 2, 65.0, "L-T support")
        self.assertEqual(evaluation(m).run(), {})

    def test_free_end_too_far_from_a_support(self):
        m = build(hanger_on_spool=False)
        hanger(m, 1, 15.0, "L-T support")                 # the far end (x 80) is 65 in from it, through FT-T
        found = evaluation(m).run()
        (key, (val, _)), = found.items()
        self.assertTrue(key.startswith("end open end of L-T-"), key)
        self.assertAlmostEqual(val, 65.0, places=1)

    def test_part_out_leaves_pipe_held_too_far_away(self):
        m = build(hanger_on_spool=False, tail=60.0)       # FT-T out face x 50, end x 110
        hanger(m, 1, 15.0, "L-T support")
        hanger(m, 2, 105.0, "L-T support")                # 55 in from the out face, 90 in from the first hanger
        found = evaluation(m).run()
        self.assertIn("held FT-T out", found)
        self.assertAlmostEqual(found["held FT-T out"][0], 55.0, places=1)
        span = [k for k in found if k.startswith("span ")]
        self.assertEqual(len(span), 1)
        self.assertNotIn("PS-", span[0])                  # the id names the pieces, never a PS number
        self.assertAlmostEqual(found[span[0]][0], 90.0, places=1)
        self.assertNotIn("held FT-T in", found)           # 15 in from the first hanger

    def test_a_welded_in_part_is_not_taken_out(self):
        m = build(hanger_on_spool=False, tail=60.0)
        hanger(m, 1, 15.0, "L-T support")
        hanger(m, 2, 105.0, "L-T support")
        found = evaluation(m, clamped=(True, False)).run()
        self.assertFalse([k for k in found if k.startswith("held ")])

    def test_side_with_no_support_that_runs_to_a_tie_in_is_not_a_finding(self):
        m = build(hanger_on_spool=False)
        hanger(m, 1, 25.0, "L-T support")                 # nothing past FT-T but the tie-in, 30 in on
        found = evaluation(m).run()
        self.assertFalse([k for k in found if k.startswith("held ")])

    def test_load_over_the_limit(self):
        m = build(hanger_on_spool=False)
        hanger(m, 1, 15.0, "L-T support")
        hanger(m, 2, 65.0, "L-T support")
        with mock.patch.object(PS, "WEIGHTS", {"FT-T": (200.0, "test record")}):
            found = evaluation(m).run()
        self.assertEqual(len([k for k in found if k.startswith("load hanger on ")]), 2)

    def test_hanger_too_near_its_tube_end(self):
        m = build(hanger_on_spool=False)
        hanger(m, 1, 15.0, "L-T support")
        hanger(m, 2, 65.0, "L-T support")
        hanger(m, 3, 29.5, "L-T support")                 # 0.5 in from the end of the first tube (x 30)
        found = evaluation(m).run()
        self.assertEqual(len([k for k in found if k.startswith("clear hanger on ")]), 1)

    def test_hanger_no_test_needs(self):
        m = build()                                       # PS-001 on the spool tube at x 40
        hanger(m, 2, 15.0, "L-T support")
        hanger(m, 3, 65.0, "L-T support")
        ev = evaluation(m)
        base = ev.run()
        self.assertEqual(base, {})
        needed = ev.needed_for(base)
        self.assertEqual(needed["PS-001-HGR"], [])        # 15 and 65 meet every test without it
        self.assertEqual(ev.run(), {})                    # the network is as it was


class AcceptedIds(unittest.TestCase):
    def test_every_record_is_keyed_by_a_finding_id_and_cites_bob(self):
        """The project's records (accepted-findings.yaml, harness/tests/test_accepted_findings.py); none in a job
        whose project has accepted nothing."""
        for k, why in PS.ACCEPTED.items():
            self.assertIn(k.split(" ")[0], accepted_kinds())
            self.assertNotRegex(k, r"PS-\d")
            self.assertIn("Bob, chat", why)


def accepted_kinds():
    import accepted_findings
    return accepted_findings.PS_KINDS


HARNESS_STR = """pipe_supports:
  - id: STR-PS-001
    sizing_load_case: {side_load_lb: 5.0, E_psi: 28000000.0, sway_limit_in: 0.1}
  - id: STR-PS-002
    max_span_in: 84
    max_held_one_side_in: 42
    approximate_weight_lb: {by_tag_prefix: {XV: 10, HV: 4}}
    values_by_od_in: {"3.0": {max_span_in: 96, max_held_one_side_in: 48}}
"""
LINES = "line_no,service_class\nW-901,hygienic\nW-902,utility-water\nS-901,steam\nC-901,\n"


class Scope(unittest.TestCase):
    """PIPE-SVC-001: STR-PS-002 runs on hygienic lines, and utility-water where the project entry lists it."""

    def rules(self, project: str, job: str = ""):
        with tempfile.TemporaryDirectory() as d:
            h, j, jb = Path(d) / "h", Path(d) / "j", Path(d) / "job"
            for x in (h, j, jb):
                x.mkdir()
            (h / "structural.yaml").write_text(HARNESS_STR, encoding="utf-8")
            (j / "structural.yaml").write_text(project, encoding="utf-8")
            (jb / "structural.yaml").write_text(job, encoding="utf-8")
            (Path(d) / "line-list.csv").write_text(LINES, encoding="utf-8")
            import rule_scope
            return PS.rules(h, j, rule_scope.line_classes(Path(d) / "line-list.csv"), jb)

    def test_job_level_scope_narrowed_by_project(self):
        job = "STR-PS-002: {applies_to: [hygienic, utility-water], values_by_od_in: {'3.0': {max_span_in: 90}}}\n"
        _, lines, _, _ = self.rules("", job)                                # no project entry: the job's scope
        self.assertEqual(lines, {"W-901", "W-902"})
        r, lines, _, _ = self.rules("STR-PS-002: {applies_to: [utility-water]}\n", job)
        self.assertEqual(lines, {"W-902"})                                  # project narrows the job
        self.assertEqual(r["by_od"][3.0]["max_span_in"], 90)                # job value over the harness's 96
        r, _, _, _ = self.rules("STR-PS-002: {applies_to: [utility-water], values_by_od_in: {'3.0': {max_span_in: 80}}}\n",
                                job)
        self.assertEqual(r["by_od"][3.0]["max_span_in"], 80)                # project value over the job's

    def test_unknown_is_not_checked(self):
        r, lines, notes, sizing = self.rules("STR-PS-002: {rule_ref: STR-PS-002, applies_to: unknown}\n")
        self.assertIsNone(lines)
        self.assertIn("applies_to unknown", notes[0])
        self.assertEqual(sizing["E_psi"], 28000000.0)
        self.assertEqual(r["by_od"][3.0]["max_span_in"], 96)
        self.assertEqual(PS.limits_for(r, 3.0)["max_held_one_side_in"], 48)
        self.assertEqual(PS.limits_for(r, 2.0)["max_held_one_side_in"], 42)

    def test_hygienic_only_and_steam_never(self):
        _, lines, notes, _ = self.rules("STR-PS-002: {applies_to: [hygienic, steam]}\n")
        self.assertEqual(lines, {"W-901"})
        self.assertTrue(any("steam ignored" in n for n in notes))
        self.assertTrue(any("C-901" in n for n in notes))                 # unknown class named, not checked

    def test_utility_water_when_listed(self):
        _, lines, _, _ = self.rules("STR-PS-002: {applies_to: 'hygienic, utility-water'}\n")
        self.assertEqual(lines, {"W-901", "W-902"})

    def test_section_layout_project_file(self):
        r, lines, notes, _ = self.rules("pipe_supports:\n  applies_to_lines: [W-901]\n"
                                        "  approximate_weight_lb: {by_tag: {STR-901: 25}}\n")
        self.assertEqual(lines, {"W-901"})
        self.assertEqual(notes, [])
        self.assertEqual(r["approx"], {"tag": {"STR-901": 25.0}, "prefix": {"XV": 10.0, "HV": 4.0}})

    def test_approximate_weights_lower_level_wins(self):
        job = "STR-PS-002: {applies_to: [hygienic], approximate_weight_lb: {by_tag_prefix: {XV: 12}}}\n"
        r, _, _, _ = self.rules("STR-PS-002: {applies_to: [hygienic], approximate_weight_lb: {by_tag: {XV-901: 7}}}\n", job)
        self.assertEqual(r["approx"]["prefix"], {"XV": 12.0, "HV": 4.0})
        self.assertEqual(r["approx"]["tag"], {"XV-901": 7.0})


class Weights(unittest.TestCase):
    def test_recorded_first(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "equipment-list.csv").write_text(
                "tag,operating_weight_lb,empty_weight_lb\nHX-901,410,300\nP-901,unknown,95\nTK-901,unknown,unknown\n",
                encoding="utf-8")
            job, prj = Path(d) / "job", Path(d) / "project"
            job.mkdir()
            prj.mkdir()
            (job / "component-register.csv").write_text(
                "component_id,revision,status,weight_lb\nCOMP-0001,A,current,7.5\nCOMP-0003,A,superseded,9\n"
                "COMP-0003,B,current,\n", encoding="utf-8")
            (prj / "component-register.csv").write_text(   # pid_tag: a register that still carries the column
                "component_id,revision,status,weight_lb,pid_tag\nCOMP-0001,A,current,99,\nCOMP-0002,A,current,4,XV-901\n"
                "COMP-0004,A,current,,PT-901\n", encoding="utf-8")
            libs = [PS.components.Library("job", job, job / "component-register.csv"),
                    PS.components.Library("project", prj, prj / "component-register.csv")]
            w = PS.recorded_weights(Path(d), libs)
        self.assertEqual(w["HX-901"][0], 410.0)                             # water full first
        self.assertEqual(w["P-901"][0], 95.0)
        self.assertEqual(w["COMP-0001"][0], 7.5)                            # job library first
        self.assertIn("job component register COMP-0001", w["COMP-0001"][1])
        self.assertEqual(w["XV-901"][0], 4.0)
        self.assertNotIn("COMP-0003", w)                                    # superseded weight not used, current blank
        self.assertNotIn("TK-901", w)
        self.assertNotIn("PT-901", w)
        approx = {"tag": {"STR-901": 25.0}, "prefix": {"XV": 10.0, "HV": 4.0}}
        with mock.patch.object(PS, "WEIGHTS", w), mock.patch.object(PS, "APPROX", approx):
            self.assertEqual(PS.comp_weight("PT-901"), (None, "not checked (no weight)"))
            self.assertEqual(PS.comp_weight("XV-901")[0], 4.0)              # the record, not the approximate 10
            lb, why = PS.comp_weight("XV-902")
            self.assertEqual(lb, 10.0)
            self.assertTrue(why.startswith(PS.APPROX_NOTE))
            self.assertEqual(PS.comp_weight("STR-901")[0], 25.0)
            self.assertEqual(PS.comp_weight("HV-901")[0], 4.0)


class ThisProject(unittest.TestCase):
    def test_main_passes_not_checked_without_scope_or_model(self):
        _, lines, _, _ = PS.rules()
        if lines and PS.rule_scope.model_missing() is None:
            self.skipTest("this project has lines in scope and a model")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "argv", ["pipe_supports.py"]):
            self.assertEqual(PS.main(), 0)
        self.assertTrue(out.getvalue().startswith("pipe_supports: PASS - not checked"))

    def test_the_harness_rule_carries_every_key_the_check_reads(self):
        r, _, _, _ = PS.rules()
        for od in (2.0, 3.0):
            lim = PS.limits_for(r, od)
            for k in ("max_span_in", "max_held_one_side_in", "max_from_pump_in", "max_load_per_hanger_lb",
                      "min_clear_of_joint_in"):
                self.assertGreater(float(lim[k]), 0, (od, k))
        for gone in ("max_from_component_in", "max_from_elbow_in", "vertical_guide_over_in"):
            self.assertNotIn(gone, r)                    # withdrawn at harness structural.yaml Rev 12
            for v in r["by_od"].values():
                self.assertNotIn(gone, v)


if __name__ == "__main__":
    unittest.main()
