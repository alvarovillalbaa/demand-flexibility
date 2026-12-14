from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_rescue import network_minimum
from rescue import inverse, required_feeder
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "workplace-ev-notice-v1"))
from capacity import Network, Obligation


class RescueTest(unittest.TestCase):
    def test_exact_piecewise_capacity(self):
        self.assertEqual(required_feeder(13, {1: 1, 2: 2}, 4), Q(9, 2))
        self.assertIsNone(required_feeder(21, {1: 1, 2: 2}, 4))

    def test_subset_cut_and_fractional_fixed_prefix(self):
        jobs = [Obligation(0, 3, 8), Obligation(1, 3, 7), Obligation(3, 6, 6)]
        trace = [(0, 1, {0: 3}), (1, 2, {0: 3, 1: 1})]
        cut = Q(3, 2)
        expected = (Q(11, 3), False)
        self.assertEqual(inverse(jobs, trace, cut, 3, 5), expected)
        counts = Counter()
        self.assertEqual(network_minimum(jobs, trace, cut, 3, 5, Network, counts), expected)
        self.assertGreater(counts["strict_cap_lower_cuts"], 0)
        self.assertEqual(counts["attaining_rescue_flows"], 1)

    def test_unlimited_feeder_cannot_restore_a_session(self):
        jobs = [Obligation(0, 3, 10)]
        for cut, expired in [(2, False), (3, True)]:
            value = (None, expired)
            self.assertEqual(inverse(jobs, [], cut, 3, 4), value)
            self.assertEqual(network_minimum(jobs, [], cut, 3, 4, Network, Counter()), value)

    def test_no_extra_when_base_cap_serves(self):
        jobs = [Obligation(1, 3, 3)]
        self.assertEqual(inverse(jobs, [], 1, 3, 3), (Q(0), False))
        self.assertEqual(network_minimum(jobs, [], 1, 3, 3, Network, Counter()), (Q(0), False))


if __name__ == "__main__":
    unittest.main()
