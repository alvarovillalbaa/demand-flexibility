from fractions import Fraction as Q
from itertools import product
import unittest

from audit_hourly import weights
from hourly import advance, heat_difference, largest_passing


class HourlyTests(unittest.TestCase):
    def test_all_endpoint_sequences_on_short_tapes(self):
        for d, heat, limits in [
            (Q(-1, 2), [3, -4, 1, -2], (Q(5, 8), Q(7, 8))),
            (Q(0), [-2, 1, -1, 0], (Q(0), Q(1))),
            (Q(4), [-1, 2, -3, 4], (Q(3, 4), Q(3, 4))),
        ]:
            close, guarded, bits = advance(d, heat, limits)
            histories = [self.propagate(d, heat, path) for path in product(limits, repeat=len(heat))]
            self.assertEqual(close, max(x[-1] for x in histories))
            self.assertEqual(guarded, max(map(max, histories)) <= 0)
            self.assertEqual(close, weights(d, heat, limits, bits))

    def propagate(self, d, heat, retention):
        states = [d]
        for x, a in zip(heat, retention, strict=True):
            states.append(a * states[-1] + (1 - a) * x)
        return states

    def test_positive_tail_on_a_day_with_no_schedule_change(self):
        limits = (Q(5, 8), Q(7, 8))
        observed, _, code = advance(Q(2), (0,) * 24, limits)
        self.assertEqual(observed, 2 * Q(7, 8)**24)
        self.assertEqual(code, "1" * 24)

    def test_exact_power_square_and_lattice_bounds(self):
        self.assertEqual(heat_difference([2, -2], [1, 1], Q(1, 2)), [Q(9, 4), Q(-7, 4)])
        for cut in (0, 346, 1000):
            self.assertEqual(largest_passing(1000, lambda n: n <= cut), cut)


if __name__ == "__main__":
    unittest.main()
