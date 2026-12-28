from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy import Offer, replay
from run import minimum_cap


class CausalChargingTests(unittest.TestCase):
    def test_priority_to_non_event_hours_keeps_exact_service(self):
        b = list(map(Q, [3, 1, 2, 6]))
        offers = [Offer(1, 4, Q(3), Q(2))]
        schedule, _ = replay('clock', b, offers, {1, 2}, None, minimum_cap)
        self.assertEqual(schedule, [0, Q(1, 2), Q(1, 2), 2])

    def test_receding_rule_sees_only_completed_hours(self):
        early = list(map(Q, [1, 2, 3, 4, 5]))
        late = list(map(Q, [1, 500, 300, 40, 5]))
        common = Offer(1, 4, Q(3), Q(2))
        future = Offer(4, 5, Q(1), Q(1))
        args = ({1, 2}, None, minimum_cap)
        a, tape_a = replay('lagged_background', early, [common], *args)
        b, tape_b = replay('lagged_background', late, [common, future], *args)
        self.assertEqual(a[:2], b[:2])
        self.assertEqual(a[1], Q(1, 2))
        self.assertEqual(tape_a[0], tape_b[0])
        self.assertEqual(sum(a), 3)
        self.assertEqual(sum(b), 4)

    def test_preceding_profile_changes_a_decision_without_target_lookahead(self):
        actual = list(map(Q, [1, 2, 3, 4]))
        history = list(map(Q, [1, 10, 1, 1]))
        offers = [Offer(1, 4, Q(3), Q(2))]
        forecast, _ = replay('previous_complete_day', actual, offers, {1, 2}, history, minimum_cap)
        fallback, _ = replay('previous_complete_day', actual, offers, {1, 2}, None, minimum_cap)
        self.assertEqual(forecast[1], 0)
        self.assertEqual(fallback[1], Q(1, 2))
        self.assertEqual(sum(forecast), sum(fallback))
