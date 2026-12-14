from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_carry import peak_change
from envelopes import State, delta_range, pack


class CarryTests(unittest.TestCase):
    def test_extremum_can_be_strictly_inside_the_opening_interval(self):
        before = [(0, 0), (1, -3), (2, -2)]
        after = [(0, -3), (1, 0), (2, -4)]
        expected = (0, 1, 0, 1)
        self.assertEqual(delta_range(before, after, 2), expected)
        paths = [[tuple(map(Q, line)) for line in p] for p in (before, after)]
        self.assertEqual(peak_change(*paths, Q(2))[:4], expected)

    def test_state_is_carried_even_through_an_unaffected_day(self):
        model = State(Q(1, 2), ("a", "b"))
        self.assertEqual(model.day({"a": [4, 0], "b": [0, 4]})["a"], [(4, 0), (2, 8), (1, 4)])
        later = model.day({"a": [0], "b": [0]})
        # Both powers are now zero. The previous state difference is still present.
        minimum, maximum, cold, start = delta_range(later["a"], later["b"], 4)
        self.assertEqual((minimum, maximum, cold, start), (8, 8, 8, 0))
        self.assertEqual(model.denominator, 8)

    def test_zero_and_unit_retention_behave_differently(self):
        ledgers = {"a": [2, 1], "b": [0, 4]}
        quick = State(Q(0), ledgers).day(ledgers)
        full = State(Q(1), ledgers).day(ledgers)
        self.assertEqual(delta_range(quick["a"], quick["b"], 4), (0, 2, 2, 0))
        self.assertEqual(delta_range(full["a"], full["b"], 4), (0, 0, 0, 0))

    def test_outward_bins_preserve_an_exact_subgrid_sign(self):
        tiny = Q(1, 1000)
        card = pack(tiny, tiny, tiny, Q(0), 1, 1, 10)
        self.assertEqual(card["class"], "increase_for_all")
        self.assertEqual(card["delta_range_scaled"], (0, 1))
        self.assertEqual(card["cold_delta_scaled"], (0, 1))
