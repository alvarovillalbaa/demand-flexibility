from fractions import Fraction as Q
from pathlib import Path
import sys
from typing import NamedTuple
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_guard import bind
from audit_guard import independent_caps, independent_selector, prefix
from guard import choose, guarded, planning_caps


class Job(NamedTuple):
    start: int
    end: int
    energy_ws: int


class GuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, _, cls.upstream, _, _, cls.owner, _, cls.network, _, _, _ = bind()

    def play(self, jobs, fraction):
        return guarded(jobs, (2, 4), 2, (2, 2, 2), fraction, self.owner, self.network, self.upstream["audit_max_jobs"])

    def test_reserve_can_recover_service_when_a_late_job_arrives(self):
        first, late = Job(2, 6, 4), Job(4, 6, 2)
        plain = self.play([first, late], Q(0))
        guarded = self.play([first, late], Q(1, 2))
        self.assertEqual(plain["energy_shortfall_ws"], 2)
        self.assertEqual(guarded["energy_shortfall_ws"], 0)
        self.assertEqual(guarded["event_peak_W"], 1)
        self.assertEqual(prefix(self.play([first], Q(1, 2))["trace"], 4), prefix(guarded["trace"], 4))

    def test_reserve_relaxes_to_keep_all_visible_service(self):
        visible = [Job(0, 6, 12)]
        event, cap = (2, 4), (2, 2, 2)
        target = planning_caps(visible, 0, Q(0), event, 2, cap, Q(1, 2), self.owner, self.network, 8)
        self.assertEqual(target, cap)
        self.assertEqual(independent_caps(visible, 0, Q(0), event, cap, 2, Q(1, 2)), cap)

    def test_reserve_is_released_even_without_a_new_arrival(self):
        result = self.play([Job(2, 6, 1)], Q(1, 2))
        self.assertEqual([d[0] for d in result["guard_decisions"]], [2, 4])
        self.assertEqual([d[-1][-1] for d in result["guard_decisions"]], [1, 2])

    def test_adaptive_selection_prioritizes_service_and_breaks_ties_smallest(self):
        fractions = (Q(0), Q(1, 5), Q(1, 2))
        totals = dict(zip(fractions, [(2, 3, -10), (1, 4, -8), (1, 4, -8)], strict=True))
        self.assertEqual(choose(totals, fractions), Q(1, 5))
        self.assertEqual(choose(totals, fractions), independent_selector(totals, fractions))
        self.assertEqual(choose(dict.fromkeys(fractions, (0, 0, 0)), fractions), 0)
