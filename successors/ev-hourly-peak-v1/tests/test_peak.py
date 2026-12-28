from fractions import Fraction as Q
from itertools import product
import unittest

from audit_peak import all_prefix_hulls, pair_support
from peak import cell, peak_gap, resolve, states, upper_lines


class PeakTests(unittest.TestCase):
    def test_no_crossing_for_parallel_and_hidden_lines(self):
        x = [(Q(1), Q(0), "a"), (Q(1), Q(-1), "b"), (Q(2), Q(-10), "c"), (Q(3), Q(0), "d")]
        self.assertEqual([s for _, _, s in upper_lines(x)], ["a", "d"])

    def test_all_selected_compared_pairs_match_brute_force(self):
        b = list(map(Q, [1, 8, 1, 7]))
        a = list(map(Q, [1, 5, 7, 3]))
        z, rates = (Q(0), Q(5)), (Q(5, 8), Q(7, 8))
        hours = range(1, 5)
        scenarios = [(states(b, x, schedule), states(a, x, schedule))
                     for x in z for schedule in product(rates, repeat=4)]
        solution = cell(b, a, hours, z, rates)
        hulls = all_prefix_hulls(b, a, z, rates)
        for row in solution["comparators"]:
            i, j = row["alternative_hour"], row["recorded_hour"]
            exact = max(y[i] - x[j] for x, y in scenarios)
            alternative_bounds = [max(y[i] - x[k] for x, y in scenarios) for k in hours]
            self.assertEqual(exact, min(alternative_bounds))
            self.assertEqual(row["pair_upper_kW2"], exact)
            self.assertEqual(pair_support(b, a, rates, hulls, i, j), exact)
        self.assertLessEqual(max(max(y[1:]) - max(x[1:]) for x, y in scenarios), solution["upper_kW2"])

    def test_higher_state_can_leave_daily_peak_unchanged(self):
        b = list(map(Q, [8, 0, 0]))
        a = list(map(Q, [8, 1, 0]))
        rates = (Q(5, 8), Q(7, 8))
        self.assertGreater(states(a, Q(0), [rates[0]]*3)[2], states(b, Q(0), [rates[0]]*3)[2])
        self.assertEqual(resolve(b, a, 0, (Q(0), Q(1)), rates, 1)["worst_peak_gap_kW2"], [0, 0])
        self.assertEqual(peak_gap(b, a, range(4), Q(0), [rates[0]]*3)["gap_kW2"], 0)


if __name__ == "__main__":
    unittest.main()
