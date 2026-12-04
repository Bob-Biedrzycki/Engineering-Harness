"""accept_preflight.finish_drawing_checks: a generator that stops is never read as a drawing that drew."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import accept_preflight as pf  # noqa: E402


class _Proc:
    def __init__(self, rc):
        self.returncode = rc

    def wait(self):
        return self.returncode


def _run(text: str, rc: int):
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "check-model-to-pid.log"
        log.write_text(text, encoding="utf-8")
        fh = open(log, encoding="utf-8")
        return pf.finish_drawing_checks({"P&ID": (_Proc(rc), fh, log)})


class FinishDrawingChecks(unittest.TestCase):
    def test_clean_run_has_no_items(self):
        items, info = _run("model-to-pid: OK - rev C; 0 layout issues; 4 clouds against Rev B\nERRORS: 0\nLAYOUT 01-PID: 0\n", 0)
        self.assertEqual(items, [])
        self.assertEqual(info["P&ID"]["clouds"], 4)

    def test_listed_errors_are_hard_items(self):
        items, _ = _run("model-to-pid: FAIL - rev C; 1 clouds against Rev B\nERRORS: 1\n  - model tag BL-04 drawn 0 times\n", 1)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["hard"])
        self.assertIn("BL-04", items[0]["text"])

    def test_exit_1_with_one_message_line_is_a_hard_item(self):
        items, info = _run("model: no L-100 path from the pump to the supply tie-in\n", 1)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["hard"])
        self.assertIn("generator stopped (exit 1)", items[0]["text"])
        self.assertIn("no L-100 path", items[0]["text"])
        self.assertIsNone(info["P&ID"]["clouds"])

    def test_other_exit_with_no_output_is_a_hard_item(self):
        items, _ = _run("", 2)
        self.assertEqual(len(items), 1)
        self.assertIn("generator stopped (exit 2): no output", items[0]["text"])


if __name__ == "__main__":
    unittest.main()
