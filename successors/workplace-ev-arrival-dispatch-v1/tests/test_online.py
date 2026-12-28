from fractions import Fraction as Q
from pathlib import Path
import sys
from typing import NamedTuple
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_online import bind, local_caps
from audit_online import oracle, prefix
from online import execute, required_peak


class Job(NamedTuple):
    start: int
    end: int
    energy_ws: int


class OnlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, upstream, _, _, cls.uniform, _, cls.network, _, _ = bind()
        cls.limit = upstream["audit_max_jobs"]

    def play(self, jobs, policy):
        return execute(jobs, (2, 4), 2, (2, 2, 2), policy, self.uniform, self.network, self.limit)

    def test_future_arrival_changes_service_but_cannot_change_executed_prefix(self):
        first = Job(2, 6, 4)
        later = Job(4, 6, 4)
        policy = "event_aware_replan"
        a = self.play([first], policy)
        b = self.play([first, later], policy)
        self.assertEqual(prefix(a["trace"], 4), prefix(b["trace"], 4))
        self.assertEqual(a["energy_shortfall_ws"], 0)
        self.assertEqual(b["energy_shortfall_ws"], 4)
        self.assertEqual(oracle([first, later], 2, (2, 4), (2, 2, 2)), 2)
        self.assertEqual(self.play([first, later], "eager_earliest_deadline")["energy_shortfall_ws"], 0)

    def test_no_power_is_sent_after_an_advance_expires_at_arrival(self):
        for mode in ("eager_earliest_deadline", "event_aware_replan"):
            row = self.play([Job(2, 1, 1)], mode)
            self.assertEqual(row["trace"], [])
            self.assertEqual(row["energy_shortfall_ws"], 1)

    def test_oracle_and_local_plan_obey_fixed_event_cap(self):
        jobs = [Job(3, 4, 2)]
        for cap, wanted in ((1, None), (2, Q(2))):
            sizes = (9, cap, 9)
            self.assertEqual(required_peak(jobs, (2, 4), 2, sizes, self.uniform, self.network, self.limit), wanted)
            self.assertEqual(oracle(jobs, 2, (2, 4), sizes), wanted)

    def test_historical_headroom_does_not_raise_the_event_cap(self):
        self.assertEqual(local_caps(7, "5/4")["before_only"], (9, 7, 7))
        self.assertEqual(local_caps(7, "5/4")["after_only"], (7, 7, 9))
