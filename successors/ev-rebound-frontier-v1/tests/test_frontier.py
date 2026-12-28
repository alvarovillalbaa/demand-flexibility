from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.with_name('metered-ev-shift-v1'))]

from frontier import clip, solve
from scheduling import summarize_load, windows


def evaluate(background, ev, event, extra):
    background = list(map(Q, background))
    ev = list(map(Q, ev))
    base = summarize_load([b + u for b, u in zip(background, ev, strict=True)], event)
    return solve(background, ev, windows(ev, extra), event, base)


class ExactFrontier(unittest.TestCase):
    def test_tradeoff_and_guard(self):
        result = evaluate([0, 0, 0], [0, 1, 0], (1,), 1)
        self.assertEqual(result['feasible_cells_kW'], [[(1, 0), (1, 1), (0, 1)]])
        self.assertEqual(result['event_first']['schedule_kWh'], [0, 0, 1])
        self.assertEqual(result['post_guarded']['schedule_kWh'], [0, 1, 0])

    def test_avoid_rebound_without_event_cost(self):
        result = evaluate([0, 0, 1, 0], [0, 1, 0, 0], (1,), 2)
        self.assertEqual(result['event_first'], result['post_guarded'])
        self.assertEqual(result['event_first']['metrics']['event_peak_kW'], 0)
        self.assertEqual(result['event_first']['metrics']['post_peak_kW'], 1)
        self.assertEqual(result['event_first']['schedule_kWh'], [0, 0, 0, 1])

    def test_exact_fractional_clipping_and_point(self):
        rect = [(Q(0), Q(0)), (Q(1), Q(0)), (Q(1), Q(1)), (Q(0), Q(1))]
        self.assertEqual(clip(rect, 2, 3, -Q(1)),
                         [(Q(1, 2), 0), (1, 0), (1, 1), (0, 1), (0, Q(1, 3))])
        point = clip(rect, 1, 1, -Q(2))
        self.assertEqual(point, [(1, 1)])
        self.assertEqual(clip(point, 1, 0, -Q(2)), [])

    def test_degenerate_event_axis_with_disjoint_sessions(self):
        result = evaluate([1, 0, 2, 0, 0, 0], [0, 1, 0, 1, 0, 0], (2,), 1)
        self.assertEqual(result['event_domain_kW'], (2, 2))
        self.assertEqual(result['event_first'], result['post_guarded'])
        self.assertEqual(result['event_first']['schedule_kWh'], [0, 1, 0, Q(1, 2), Q(1, 2), 0])


if __name__ == '__main__':
    unittest.main()
