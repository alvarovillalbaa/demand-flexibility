from collections import namedtuple
from fractions import Fraction as Q
import unittest

from audit_prefix import crossing_direct
from prefix_loss import measure

Job = namedtuple("Job", "start end energy_ws")


class PrefixLossTests(unittest.TestCase):
    def compare(self, jobs, trace, event=(2, 6), rate=1, caps=(1, 1, 1)):
        args = jobs, trace, event, rate, caps, 10
        result = measure(*args)
        self.assertEqual(result, crossing_direct(*args))
        return result

    def test_hidden_loss_until_new_request(self):
        jobs = [Job(0, 10, 4), Job(4, 10, 6)]
        result = self.compare(jobs, [(4, 6, {1: 1}), (6, 10, {1: 1})])
        self.assertEqual(result["initial_ws"], 0)
        self.assertEqual(result["first_growth_s"], 0)
        self.assertEqual(result["first_arrived_only_growth_s"], 4)
        self.assertEqual(result["terminal_ws"], 4)

    def test_fractional_onset_beyond_event(self):
        result = self.compare([Job(0, 10, 7)], [], rate=2, caps=(2, 2, 2))
        self.assertEqual(result["first_growth_s"], Q(13, 2))
        self.assertEqual(result["first_arrived_only_growth_s"], Q(13, 2))
        self.assertEqual(result["event_end_ws"], 0)
        self.assertEqual(result["terminal_ws"], 7)

    def test_initial_failure_does_not_imply_policy_growth(self):
        result = self.compare([Job(0, 10, 12)], [(0, 2, {0: 1}), (2, 6, {0: 1}), (6, 10, {0: 1})])
        self.assertEqual(result["initial_ws"], 2)
        self.assertEqual(result["terminal_ws"], 2)
        self.assertIsNone(result["first_growth_s"])
        self.assertIsNone(result["first_arrived_only_growth_s"])

    def test_preserves_expired_unmet_energy(self):
        result = self.compare([Job(0, 2, 2), Job(3, 10, 3)], [(3, 6, {1: 1})])
        self.assertEqual(result["event_start_ws"], 2)
        self.assertEqual(result["event_end_ws"], 2)
        self.assertEqual(result["terminal_ws"], 2)


if __name__ == "__main__":
    unittest.main()
