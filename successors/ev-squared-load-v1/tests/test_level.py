from fractions import Fraction as Q
import unittest

from level import allocate


class LevelTests(unittest.TestCase):
    def test_signed_net_equalizes_across_both_signs(self):
        self.assertEqual(allocate([Q(-2), Q(0)], [Q(5), Q(5)], Q(4)), [3, 1])

    def test_exact_inversion_with_active_capacity(self):
        self.assertEqual(allocate([Q(0), Q(1), Q(4)], [Q(1), Q(5), Q(2)], Q(5)),
                         [1, Q(7, 2), Q(1, 2)])
        self.assertEqual(allocate([Q(0), Q(4)], [Q(1), Q(2)], Q(0)), [0, 0])
        self.assertEqual(allocate([Q(0), Q(4)], [Q(1), Q(2)], Q(3)), [1, 2])

    def test_infeasible_energy_fails(self):
        with self.assertRaises(ValueError):
            allocate([Q(0), Q(4)], [Q(1), Q(2)], Q(4))
