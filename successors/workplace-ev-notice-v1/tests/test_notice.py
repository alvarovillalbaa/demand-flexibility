from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capacity import Obligation, peak, split


class NoticeTests(unittest.TestCase):
    def test_pre_and_post_service_extremes(self):
        bounds = split(Obligation(0, 20, 120), (5, 15), 10)
        self.assertEqual(bounds, [Obligation(5, 15, 20), Obligation(5, 15, 70)])
        self.assertEqual(peak(bounds[:1], (5, 15), 10), (20, 2))
        self.assertEqual(peak(bounds[1:], (5, 15), 10), (70, 7))

    def test_subset_cut_is_stricter_than_event_mean(self):
        constraints = [Obligation(0, 5, 30), Obligation(0, 5, 30)]
        self.assertEqual(peak(constraints, (0, 10), 10), (60, 12))

    def test_overlapping_sessions_use_available_rerouting(self):
        constraints = [Obligation(0, 10, 30), Obligation(0, 5, 50)]
        self.assertEqual(peak(constraints, (0, 10), 10), (80, 10))
        self.assertEqual(peak([Obligation(0, 5, 0)], (0, 10), 10), (0, 0))

    def test_fractional_optimum_brackets_to_one_watt(self):
        self.assertEqual(peak([Obligation(1, 4, 10)], (0, 10), 10), (10, 4))


if __name__ == "__main__":
    unittest.main()
