from collections import namedtuple
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deadlines import capacity, inverse_time, knots

Job = namedtuple("Job", "start end energy_ws")


class DeadlineRecoveryTest(unittest.TestCase):
    def test_exact_root_after_deadline_crosses_release(self):
        jobs = (Job(0, 2, 7), Job(3, 5, 7))
        self.assertEqual(knots(jobs, 3), [0, 1, 3])
        self.assertEqual(capacity(jobs, Q(1), 2, 2), 12)
        self.assertEqual(inverse_time(jobs, 2, 2, 3), 2)
        self.assertEqual(inverse_time(jobs, None, 2, 3), Q(3, 2))

    def test_feeder_capacity_cannot_replace_individual_time(self):
        self.assertIsNone(inverse_time([Job(0, 1, 5)], None, 1, 3))
        self.assertEqual(inverse_time([Job(0, 1, 5)], None, 1, 4), 4)

    def test_zero_when_existing_windows_already_fit(self):
        self.assertEqual(inverse_time([Job(0, 2, 1)], 1, 2, 3), 0)
        self.assertEqual(inverse_time([], 1, 2, 3), 0)
