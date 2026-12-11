import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import solid_clash as SC


class SolidClashConnections(unittest.TestCase):
    def test_only_declared_field_ports_have_field_connection_reason(self):
        item = SimpleNamespace(field_ports={"branch": "plant feed, H-19"})
        self.assertEqual(SC.field_port_reason(item, "branch"), "plant feed, H-19")
        self.assertIsNone(SC.field_port_reason(item, "in"))
        self.assertIsNone(SC.field_port_reason(SimpleNamespace(), "branch"))

    def test_instrument_fill_supplies_both_physical_endpoints(self):
        items = [SimpleNamespace(weld_fill=[{"p0": (1, 2, 3), "p1": (2, 2, 3)}]),
                 SimpleNamespace()]
        self.assertEqual(list(SC.weld_fill_endpoints(items)), [(1, 2, 3), (2, 2, 3)])

    def test_gasket_must_seat_on_both_sides(self):
        for sides, expected in [((0.0, 0.0), True), ((0.0, 0.04), False), ((None, 0.0), False)]:
            with self.subTest(sides=sides):
                self.assertEqual(SC.gasket_seated(*sides), expected)
