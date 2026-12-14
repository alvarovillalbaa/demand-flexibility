from fractions import Fraction as Q
from pathlib import Path
import sys
from typing import NamedTuple
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_reserve import basis, event_minimum, inverse
from reserve import advance, reserve_at_most


class Obligation(NamedTuple):
    start: int
    end: int
    energy_ws: int


class ReserveTests(unittest.TestCase):
    def test_advance_preserves_arrival_energy_and_original_job(self):
        rows = [Obligation(1, 9, 12)]
        self.assertEqual(advance(rows, 2, 2), [Obligation(1, 7, 12)])
        self.assertIsNone(advance(rows, 3, 2))
        self.assertEqual(rows, [Obligation(1, 9, 12)])

    def test_seconds_threshold_includes_exact_feasible_equality(self):
        self.assertEqual(reserve_at_most(lambda s: s <= 7, 10), 7)
        self.assertEqual(reserve_at_most(lambda s: s <= 11, 10), 10)
        self.assertIsNone(reserve_at_most(lambda s: False, 10))

    def test_fractional_exact_inverse_and_shared_cap_failure(self):
        self.assertEqual(inverse(6, [(2, 2), (5, 3)]), Q(6, 5))
        self.assertEqual(inverse(13, [(2, 2), (5, 3)]), 3)
        self.assertIsNone(inverse(20, [(2, 2), (5, 3)]))
        data = basis([(8, 14, 12), (8, 14, 12)], 0, 2, (0, 10))
        self.assertIsNone(event_minimum(data, 5, 3))
        self.assertEqual(event_minimum(data, 5, 4), 4)

    def test_after_only_gain_can_disappear_when_window_shortens(self):
        data = basis([(5, 17, 12)], 0, 2, (5, 10))
        self.assertEqual(event_minimum(data, 1, 2), 0)
        shorter = basis([(5, 17, 12)], 2, 2, (5, 10))
        self.assertEqual(event_minimum(shorter, 1, 2), Q(2, 5))
