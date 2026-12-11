"""Unit tests of harness/checks/sheet_face.py (DRF-FACE-001: what may print on a drawing sheet)."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "CLAUDE.md").exists())
spec = importlib.util.spec_from_file_location("sheet_face", ROOT / "harness" / "checks" / "sheet_face.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)


class CheckTextTests(unittest.TestCase):
    def bad(self, s, what):
        r = sf.check_text(s)
        self.assertTrue(any(what in x for x in r), f"{s!r} -> {r}")

    def good(self, s):
        self.assertEqual(sf.check_text(s), [], s)

    # --- Bob's highlighted items on the spool drawing notes (review notes, 2026-11-16) ---
    def test_bob_highlights_fail(self):
        self.bad("PRODUCT-CONTACT FINISH PER LINE (SAN-RA-001).", "design rule id")
        self.bad("LASER CUT TO LENGTH (TR-14).", "requirement")
        self.bad("PER ASME BPE PART DT (GDT-PIPE-001).", "design rule id")
        self.bad("NO COPY ON HAND (job/design-rules/tolerancing.yaml).", "repo")
        self.bad("PIECES ARE SPLIT AT EVERY WELD (TR-24).", "requirement")
        self.bad("ARE X.XXX (TOLERANCE BLOCK; BRIEF RULE 15).", "internal word")
        self.bad("GASKETS: EPDM PEROXIDE-CURED; UNKNOWN (UTILITY, SAN-UTIL-001).", "unknown")
        self.bad("THE DEC-0050 UNITS-DIGIT NUMBERS IS OPEN QUESTION Q-0003", "decision")
        self.bad("THE DEC-0050 UNITS-DIGIT NUMBERS IS OPEN QUESTION Q-0003", "question")
        self.bad("ASSUMPTION: DATUM A IS THE PLANE OF THE FOOT POST BOTTOM ENDS", "ASSUMPTION")
        self.bad("WHICH ARE NOT ONE PLANE ON THIS FRAME. FOR BOB'S REVIEW.", "name")
        self.bad("butt weld, tube to fitting (WPS per SAN-WELD-001 / ASME IX)", "design rule id")
        self.bad("LINE NUMBERS PER LINE-NUM-001", "design rule id")

    def test_old_footer_fails(self):
        self.bad("Doc ID CIP-TYP-SPL-001 | spool_drawing.py | model CIP-TYP-MDL-001-B Rev A | text-to-cad "
                 "engineering-drawing (cadgen 0.7.24) | ezdxf 1.4.5", "repo file name")
        self.bad("text-to-cad engineering-drawing (cadgen 0.7.24)", "software")

    def test_register_and_holds(self):
        self.bad("SOURCE: COMP-0062 E+H PROMAG", "component register")
        self.bad("cmp-0014 HANGER", "component register")
        self.bad("CUSTOMER SPEC (H5)", "hold")
        self.bad("SEE EC-03", "equipment concern")
        self.bad("R" "FI-0149", "question")

    def test_model_record_codes(self):
        self.bad("FIRST-PASS SECTION (A-19, A-45)", "internal record")
        self.bad("[GN-LASER, GN-A19]", "internal record")
        self.bad("FLUSH WITH THE TOP (SI-02, SH-06)", "internal record")
        self.good("SECTION A-A")
        self.good("TANK MODIFICATION ITEM M-14")

    def test_reviewer_request_01(self):
        self.bad("DRAWN FROM CIP-TYP-MDL-001-B REV A", "model number")
        self.bad("model Project-5555-01-MDL-001 Rev B", "model number")
        self.bad("(A-127)", "internal record")
        self.bad("McMaster 4322K153 304 SS clamp / McMaster 1100N15 EPDM gasket", "commodity maker")
        self.good("HX-101 SHELL AND TUBE HEAT EXCHANGER McMaster-Carr 35185K48")   # specified equipment keeps its maker
        for s in ("IN THE ROUTING REPORT", "PER THE LINE LIST", "THE LAYOUT NOTE", "COMPONENT REGISTER",
                  "AT ITS WELD-MAP POSITION", "AS THE MODEL WRITES THEM", "WELD CENTRE AS MODELLED", "(FILED MODEL)",
                  "CPME COMPONENTS PLACED WHOLE"):
            self.bad(s, "reports and lists")
        for s in ("PLACEHOLDER LEVELLING FOOT", "FIRST-PASS SECTIONS", "THE GAP IS ASSUMED", "STALE"):
            self.bad(s, "assumption wording")
        for s in ("HOLD (NOT RECEIVED)", "UNTIL GATE 3 IS APPROVED", "FOR ENGINEER'S REVIEW", "REV 1, FOR REVIEW",
                  "CARRIED FROM AN EARLIER JOB"):
            self.bad(s, "hold, gate")
        for s in ("AIR CARRIES NO SAN RULE", "CPM-200", "PARTSLIB"):
            self.bad(s, "rule family")
        self.good("THE MEMBER TABLE IS THE CUT LIST")
        self.good("WELD AND HOLD FOR INSPECTION")

    # --- second reviewer (2026-11-16) ---
    def test_question_and_hold_numbers(self):
        self.bad("OPEN QUESTION Q-10", "question")
        self.bad("SEE Q-0003", "question")
        self.bad("CUSTOMER SPEC H-19", "hold")
        self.good("W6X12 H-BEAM")
        self.good("H-BEAM BASE")

    def test_ds22_prr_and_calc_items(self):
        self.bad("PER PRR-04", "revision request")
        self.bad("WEIGHT FROM W-12", "calculation item")
        for s in ("W6X12 BEAM", "WELD W01", "L-100-SP03-W01", "FW-068", "W 6 X 12"):
            self.good(s)

    def test_ds22_columns_and_register(self):
        self.bad("WEIGHT: weight_basis", "column")
        self.bad("SIZE_IN 0.065", "column")
        self.bad("WEIGHT PER REGISTER", "register")
        self.bad("REGISTER DESCRIPTION", "register")
        self.bad("UNREGISTERED PART", "register")
        self.good("REGISTERED TRADEMARK")       # not "unregistered"

    def test_ds22_model_revision(self):
        self.bad("DRAWN FROM THE MODEL REV B", "model revision")
        self.bad("REV C MODEL", "model revision")
        self.bad("FROM BUILD revB-full-007", "model revision")
        for s in ("REV A", "REVISION", "A", "REV  DESCRIPTION  DATE", "FAST-001 - NOT ISSUED", "REV A, FIRST ISSUE"):
            self.good(s)

    def test_signed_axis_letters(self):
        for s in ("TK-101 STAND -X END MEMBER", "-X END 45 DEG MITRE", "FRONT RAIL FM-003, +X LEG INTO FM-002",
                  "TK-101 LEG -X", "TK-101 TANK LEG (-X, REAR)", "THE +Y SIDE", "+Z END"):
            self.bad(s, "model axis")
        for s in ("X FROM C", "Y FROM B", "Z FROM A", "X FR C", "4 X 3 X .188 RECT TUBE", "SECTION X-X",
                  "+/-.010", "1-1/2 X 3", "TK-101 END", "FRONT", "W6X12"):
            self.good(s)

    def test_ds27_model_revision_in_words(self):
        for s in ("BRANCH DESIGN OPEN FOR THE NEXT MODEL REVISION", "AT THE NEXT REVISION", "MODEL REVISIONS",
                  "THE REVISION OF THE MODEL"):
            self.bad(s, "model revision")
        for s in ("REVISION", "REVISION BLOCK", "REVISIONS ARE CLOUDED", "MODEL NO. 12 PUMP"):
            self.good(s)

    def test_internal_words(self):
        for w in ("PER THE TAKEOFF", "FROM THE MANIFEST", "HELPER 3", "ORCHESTRATOR", "HARNESS RULE"):
            self.bad(w, "internal word")

    # --- what may print ---
    def test_public_standards_pass(self):
        for s in ("WELD ACCEPTANCE PER AWS D18.1.", "WPS PER ASME IX.", "TOLERANCES PER PFI ES-3.",
                  "HYGIENIC TUBE AND FITTINGS PER ASME BPE PART DT.", "DIMENSIONING PER ASME Y14.5-2018.",
                  "MATERIAL ASTM A270 S2 316L", "AWS D1.1/D1.1M STRUCTURAL WELDING"):
            self.good(s)

    def test_tags_lines_spools_pass(self):
        for s in ("PI-101", "TCV-101", "FM-001", "PS-040", "PL-004", "L-100-SP03", "L-100-SP03-W01", "HWS-201",
                  "STR-101", "J104", "TK-101 END ELEVATION", "OI-3", "SEE OPEN ITEM OI-2"):
            self.good(s)

    def test_drawing_numbers_pass(self):
        for s in ("SEE CIP-TYP-DET-001 DETAIL D3.", "CIP-TYP-FRM-001", "Project-5555-01-FRM-001",
                  "CIP-TYP-PSP-001", "SET ON THE SKID PER Project-5555-01-ISO-001."):
            self.good(s)

    def test_tbd_passes(self):
        self.good("TBD COMMODITY; MANUFACTURER NOT SELECTED")
        self.good("GASKET CURE TBD; CONFIRM AT PURCHASE")

    def test_own_footer_passes(self):
        self.good("job/Typical-CIP-TYP/03_Working_Design/Fast_Edits/Fast_Drawings/CIP-TYP-SPL-001/"
                  "CIP-TYP-SPL-001-revA-fast-001/CIP-TYP-SPL-001-revA-fast-001.dxf")
        self.good("job/Typical-CIP-TYP/03_Working_Design/CAD/06_Drawings/Piping_Spools/revC/CIP-TYP-SPL-001/"
                  "CIP-TYP-SPL-001-revA-fast-001/CIP-TYP-SPL-001-revA-fast-001.dxf")
        self.good("job/Project-5555-01-CIP-001/06_Issued_Revisions/Drawings/Project-5555-01-SPL-001/"
                  "Project-5555-01-SPL-001-revA/Project-5555-01-SPL-001-revA.dwg")
        # the file name only (toolkit FOOTER_FORM = "name")
        self.good("CIP-TYP-FRM-001-revA-fast-009.dxf")
        self.good("Project-5555-01-PSP-001-first-fast-007.dxf")
        self.good("Project-5555-01-SPL-001-revA.dwg")
        self.bad("spool_drawing.py", "repo file name")
        # but not a script path dressed as a footer
        self.bad("job/Typical-CIP-TYP/03_Working_Design/CAD/06_Drawings/Generators/piping/spool_drawing.py",
                 "repo")

    def test_words_inside_others_pass(self):
        self.good("BRIEFLY HOLD TACKS")       # not the word "brief"
        self.good("H2O")                      # not a hold number


class CustomerNameTests(unittest.TestCase):
    """The customer is private on every sheet not made for them (Bob, chat, 2026-11-17). Invented names only."""

    def setUp(self):
        self._c, self._d = sf._CUSTOMERS, sf._CUSTOMER_DRAWINGS
        sf._CUSTOMERS = sf.customer_patterns(["Example Beverage Co.", "EBC Plant 4", "unknown", ""])
        sf._CUSTOMER_DRAWINGS = ["project-0000-00-pid-001"]

    def tearDown(self):
        sf._CUSTOMERS, sf._CUSTOMER_DRAWINGS = self._c, self._d

    def bad(self, s):
        self.assertTrue(any("customer's name" in x for x in sf.check_text(s)), s)

    def good(self, s):
        self.assertFalse(any("customer's name" in x for x in sf.check_text(s)), s)

    def test_name_and_forms_fail(self):
        for s in ("EXAMPLE BEVERAGE CO.", "Example Beverage Co", "PROJECT EXAMPLE BEVERAGE", "EXAMPLE  BEVERAGE, CO.",
                  "EXAMPLE-BEVERAGE SKID", "SHIP TO EBC PLANT 4"):
            self.bad(s)

    def test_other_words_pass(self):
        for s in ("CUSTOMER SPEC", "BEVERAGE GRADE EPDM", "EXAMPLES OF BEVERAGE LINES", "0000-00 ESTIMATING & QUOTING",
                  "TYPICAL", "TBD", "UNKNOWNS"):
            self.good(s)

    def test_no_name_no_pattern(self):
        self.assertEqual(sf.customer_patterns(["unknown", "", "TBD", "N/A", "AB"]), [])
        self.assertEqual(len(sf.customer_patterns(["Example Beverage Co."])), 2)     # as given, and without "Co."
        self.assertEqual(len(sf.customer_patterns(["Example Beverage"])), 1)

    def test_made_for_the_customer(self):
        self.assertEqual(sf.check_text("EXAMPLE BEVERAGE CO.", customer_ok=True), [])
        self.assertTrue(sf.made_for_customer("x/Project-0000-00-PID-001-revB.dxf"))
        self.assertTrue(sf.made_for_customer("Project-0000-00-PID-001-revB-fast-003.dxf"))
        self.assertFalse(sf.made_for_customer("Project-0000-00-PID-0010-revA.dxf"))
        self.assertFalse(sf.made_for_customer("Project-0000-00-FRM-001-first-fast-002.dxf"))

    def test_dxf(self):
        import ezdxf
        with tempfile.TemporaryDirectory() as td:
            for name, want in (("Project-0000-00-FRM-001-first-fast-001.dxf", 1),
                               ("Project-0000-00-PID-001-revA.dxf", 0)):
                doc = ezdxf.new()
                doc.modelspace().add_text("EXAMPLE BEVERAGE CO.", dxfattribs={"insert": (0, 0)})
                p = Path(td) / name
                doc.saveas(p)
                self.assertEqual(len(sf.check_dxf(p)), want, name)


class CheckDxfTests(unittest.TestCase):
    def test_dxf_round_trip(self):
        import ezdxf
        doc = ezdxf.new()
        msp = doc.modelspace()
        msp.add_text("WPS PER ASME IX", dxfattribs={"insert": (10, 10)})
        msp.add_text("FINISH (SAN-RA-001)", dxfattribs={"insert": (10, 20)})
        msp.add_mtext("NOTE (TR-24)\\PSECOND LINE", dxfattribs={"insert": (10, 30)})
        blk = doc.blocks.new("TB")
        blk.add_text("model CIP-TYP-MDL-001-B | ezdxf 1.4.5", dxfattribs={"insert": (0, 0)})
        msp.add_blockref("TB", (0, 0))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.dxf"
            doc.saveas(p)
            f = sf.check_dxf(p)
            reasons = " ".join(x.reason for x in f)
            self.assertIn("SAN-RA-001", reasons)
            self.assertIn("TR-24", reasons)
            self.assertIn("software", reasons)
            self.assertNotIn("ASME IX", reasons)
            self.assertEqual(sf.main([str(p)]), 1)
            clean = ezdxf.new()
            clean.modelspace().add_text("WPS PER ASME IX", dxfattribs={"insert": (0, 0)})
            q = Path(td) / "c.dxf"
            clean.saveas(q)
            self.assertEqual(sf.main([str(q)]), 0)

    def test_missing_path_is_error(self):
        self.assertEqual(sf.main(["no/such/file.dxf"]), 3)

    def test_no_args_never_errors(self):
        # CI runs every check with no arguments: newest fast drawings only, or a PASS when there are none
        self.assertIn(sf.main([]), (0, 1))

    def test_newest_run_per_document_across_model_revision_folders(self):
        # 06_Drawings/<kind>/rev<X>/<DOC-ID>/<run>/: one series of run numbers per document across the rev folders
        with tempfile.TemporaryDirectory() as td:
            fd = Path(td) / "06_Drawings"
            for kind, rev, doc, run in (("General_Arrangement", "revB", "X-GA-001", "X-GA-001-revA-fast-001"),
                                        ("General_Arrangement", "revC", "X-GA-001", "X-GA-001-revA-fast-003"),
                                        ("General_Arrangement", "revC", "X-GA-001", "X-GA-001-revA-fast-002"),
                                        ("Tanks", "revB", "X-TNK-001", "X-TNK-001-first-fast-004"),
                                        ("Tanks", "notes", "X-TNK-001", "X-TNK-001-first-fast-009")):
                d = fd / kind / rev / doc / run
                d.mkdir(parents=True)
                (d / f"{run}.dxf").write_text("", encoding="utf-8")
            (fd / "Assembly_Installation" / "revC" / "X-Full Planset").mkdir(parents=True)
            (fd / "Generators").mkdir()
            self.assertEqual([p.name for p in sf._latest_runs(sorted(p for p in fd.iterdir()))],
                             ["X-GA-001-revA-fast-003.dxf", "X-TNK-001-first-fast-004.dxf"])


if __name__ == "__main__":
    unittest.main()
