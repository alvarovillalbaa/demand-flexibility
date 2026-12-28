from fractions import Fraction as Q
import unittest

from thermal import bisect, losses, peak, signs


class ThermalTests(unittest.TestCase):
    def test_same_peak_and_energy_can_raise_periodic_peak(self):
        a, b = (losses(list(map(Q, row))) for row in ([3, 0, 3, 0], [3, 3, 0, 0]))
        self.assertEqual((peak(a, Q(0)), peak(b, Q(0))), (9, 9))
        self.assertEqual((peak(a, Q(1)), peak(b, Q(1))), (Q(9, 2), Q(9, 2)))
        self.assertEqual((peak(a, Q(1, 2)), peak(b, Q(1, 2))), (6, Q(36, 5)))
        self.assertEqual([r["sign"] for r in signs(a, b, 2)], ["higher"])

    def test_circular_time_shift_preserves_thermal_peak(self):
        a, b = (losses(list(map(Q, row))) for row in ([3, 0, 1, 0], [0, 3, 0, 1]))
        self.assertEqual(signs(a, b, 1), [{"index": 0, "depth": 0, "sign": "equal_set"}])

    def test_scaled_bernstein_split(self):
        self.assertEqual(bisect((0, 0, 4)), ((0, 0, 4), (4, 8, 16)))
