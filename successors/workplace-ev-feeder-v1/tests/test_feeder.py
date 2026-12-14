from fractions import Fraction as Q
from typing import NamedTuple
import unittest

from feeder import Day, tradeoff
from run import HERE, load, upstream


class Session(NamedTuple):
    start: int
    end: int
    energy_ws: int


class SharedCapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.network, _, _ = upstream(load(HERE / "protocol.json"))

    def solve(self, jobs, rate):
        return tradeoff(Day(jobs, (1, 2), rate, self.network, 8), Q("5/4"))

    def test_outside_only_job_competes_with_overlapping_job(self):
        result = self.solve([Session(0, 1, 2), Session(0, 2, 2)], 2)
        self.assertEqual(result, {"reference_W": 2, "free_outside_event_W": 0,
                                  "reference_outside_event_W": 2, "headroom_outside_event_W": 1,
                                  "required_outside_for_zero_W": 4})

    def test_event_only_obligation_is_necessary_under_any_outside_cap(self):
        result = self.solve([Session(1, 2, 2), Session(2, 3, 2)], 2)
        self.assertEqual(result["free_outside_event_W"], 2)
        self.assertIsNone(result["required_outside_for_zero_W"])

    def test_integer_watt_is_ceiling_of_fractional_optimum(self):
        day = Day([Session(0, 3, 4)], (1, 2), 3, self.network, 8)
        self.assertEqual(day.least(lambda v: (v, v), 3), 2)
        self.assertEqual(day.counts["exhaustive_job_subset_certificates"], 2)

    def test_unrelated_third_slice_cannot_hide_deadline_obstruction(self):
        day = Day([Session(0, 2, 6), Session(2, 5, 1)], (1, 2), 3, self.network, 8)
        self.assertFalse(day.feasible(0, 6, certify=True))
        self.assertTrue(day.feasible(3, 3, certify=True))
