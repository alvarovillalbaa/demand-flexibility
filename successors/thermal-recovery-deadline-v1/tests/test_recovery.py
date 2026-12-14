"""Check exact deadlines, zero heat auxiliaries, and active cap certificates."""

from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_recovery import verify
from recovery import Hour, Store, minimum


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(Q(1), Q(1), Q(1), Q(3), Q(1, 50), Q(11, 50))
        self.hour = Hour(Q(2), Q(2), Q(0), Q(4))

    def test_extra_stock_requires_exact_incremental_power(self):
        rows, bases = [self.hour], [Q(61, 50)]
        result = minimum(rows, bases, self.store, Q(0), Q(1))
        self.assertEqual(result["minimum_kW"], Q(1, 2))
        verify(result, rows, bases, self.store, Q(0), Q(1))

    def test_no_heat_pays_only_idle_auxiliary(self):
        rows, bases = [self.hour], [Q(1, 50)]
        result = minimum(rows, bases, self.store, Q(2), Q(0))
        self.assertEqual(result["minimum_kW"], 0)
        self.assertEqual(result["electrical_path_kW"], [Q(1, 50)])
        verify(result, rows, bases, self.store, Q(2), Q(0))

    def test_required_command_rate_can_set_the_peak(self):
        rows, bases = [Hour(Q(4), Q(2), Q(1), Q(6))], [Q(0)]
        result = minimum(rows, bases, self.store, Q(3), Q(0))
        self.assertEqual(result["certificate"], {"kind": "local_power", "hour": 0})
        self.assertEqual(result["minimum_kW"], Q(18, 25))
        verify(result, rows, bases, self.store, Q(3), Q(0))

    def test_later_floor_uses_weighted_loss(self):
        store = self.store._replace(retention=Q(1, 2))
        rows, bases = [self.hour] * 2, [Q(0), Q(0)]
        result = minimum(rows, bases, store, Q(2), Q(2))
        self.assertEqual(result["minimum_kW"], Q(86, 50))
        verify(result, rows, bases, store, Q(2), Q(2))
