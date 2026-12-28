from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

from frontier import available, flow, frontier, least, model, phase_lines, zero_constraints


BASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(BASE / x) for x in ("workplace-ev-feeder-v1", "workplace-ev-notice-v1")]
try:
    from capacity import Network, Obligation
    from feeder import Day
finally:
    del sys.path[:2]


class AsymmetricCapTest(unittest.TestCase):
    def test_concave_pieces_match_available_energy(self):
        slices = [(0, 2), (2, 3), (4, 1)]
        lines = phase_lines(slices)
        self.assertEqual(lines, ((4, 0), (1, 6), (0, 10)))
        for cap in (Q(0), Q(1, 2), Q(2), Q(3), Q(4), Q(5)):
            self.assertEqual(available(lines, cap), sum(min(p, cap) * d for p, d in slices))

    def test_floor_kinks_and_saturation(self):
        cuts = {(2, 1): 6, (1, 1): 4, (1, 0): 1, (3, 2): 8}
        self.assertEqual(frontier(cuts, 10), ((1, 4), (2, 2), (4, 0), (10, 0)))

    def test_fractional_event_minimum_with_full_service(self):
        event = (2, 4)
        day = Day((Obligation(0, 6, 12), Obligation(2, 6, 7)), event, 5, Network, 8)
        group, subsets = model(day, event)
        a, b = Q(1, 3), Q(13, 3)
        limit = least(subsets, 1, (a, None, b))
        self.assertEqual(limit, Q(29, 6))
        self.assertTrue(flow(day, group, (a, limit, b)))
        self.assertFalse(flow(day, group, (a, limit - Q(1, 100), b)))
        self.assertTrue(flow(day, group, (6, 0, 5)))

    def test_inside_only_obligation_makes_zero_infeasible(self):
        day = Day((Obligation(2, 4, 2),), (2, 4), 5, Network, 8)
        group, subsets = model(day, (2, 4))
        self.assertIsNone(frontier(zero_constraints(subsets), day.high))
        self.assertFalse(flow(day, group, (5, 0, 5)))
        self.assertEqual(least(subsets, 1, (0, None, 0)), 1)
