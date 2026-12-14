from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_guard import day_bounds
from run_guard import choose_day
from guard import baseline_room, constraints, limit, optimum


class ThermalGuardTests(unittest.TestCase):
    def test_minimum_slack_accounts_for_switches_of_the_active_peak(self):
        power = [Q(1), Q(3), Q(2)] + [Q(0)]*21
        interval = Q(0), Q(12)
        actual, close = baseline_room(power, Q(1,2), interval)
        expected, end = day_bounds(power, Q(1,2), interval)
        self.assertEqual(actual, expected[:-1]+[Q(0)])
        self.assertEqual(close, end)

    def test_last_feasible_lattice_step_of_closed_quadratic_interval(self):
        self.assertEqual(limit([(Q(-1), Q(0), Q(4))], 1000), 500)
        self.assertEqual(limit([(Q(0), Q(1), Q(1))], 1000), 0)

    def test_event_peak_has_interior_minimum_and_tests_adjacent_steps(self):
        self.assertEqual(optimum([Q(10), Q(0)], [Q(-5), Q(15)], [0,1], 1000, 1000), 500)
        self.assertEqual(optimum([Q(10), Q(0)], [Q(-5), Q(15)], [0,1], 400, 1000), 400)

    def test_fallback_carries_cooler_closing_state(self):
        data = {"gross": [Q(1)]*24}
        case, tail = choose_day(data, {}, [1,2], {"a": ("gross", Q(1,2), [Q(0)]*24)}, {"a": Q(-1)}, 1000, "partial_schedules")
        self.assertEqual(case["selected"], "recorded")
        self.assertEqual(tail, {"a": Q(-1, 2**24)})
        self.assertEqual(constraints([Q(3)], [Q(-1)], Q(1,2), Q(-1), [Q(0)]), [(Q(-1,2), Q(-3), Q(1,2))])
