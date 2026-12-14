from datetime import datetime,timezone
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scheduling import minimum_cap,solve,windows
from source import HOUR,reading
from verify_ev import jobs,verify_schedule
sys.path.pop(0)


class EVShifting(unittest.TestCase):
    def test_breakpoint_certificate(self):
        self.assertEqual(minimum_cap([Q(1),Q(2)],[Q(1),Q(2)],Q(2)),Q(3))
        self.assertEqual(minimum_cap([],[],Q(0)),0)

    def test_evening_objective_can_force_new_daily_peak(self):
        base,ev = [Q(0)]*24,[Q(0)]*24
        event = [16,17,18,19]
        for slot in event:
            base[slot] = Q(2)
        base[20],ev[19] = Q(7,2),Q(2)
        for evening,peak,event_peak in ((True,Q(11,2),Q(2)),(False,Q(15,4),Q(15,4))):
            card = solve(base,ev,windows(ev,1),event,evening)
            self.assertEqual(card['metrics']['day_peak_kW'],peak)
            self.assertEqual(card['metrics']['event_peak_kW'],event_peak)
            verify_schedule(base,ev,event,jobs(ev,1),card,evening)

    def test_multiple_sessions_are_not_pooled(self):
        ev = list(map(Q,(0,1,1,0,2,0)))
        found = windows(ev,6)
        self.assertEqual([(s.first,s.deadline,s.energy) for s in found],[(1,4,2),(4,6,2)])

    def test_meter_admission_protects_residual_and_flags(self):
        stamp = datetime(2016,1,1,tzinfo=timezone.utc)
        left = (Q(0),)*4
        current = (Q(1),Q(0),Q(1),Q(3))
        columns = ['import','export','pv','ev']
        rows = {stamp-HOUR:(left,set()),stamp:(current,set())}
        self.assertEqual(reading(rows,stamp,columns),('negative_background',None))
        rows[stamp-HOUR][1].add('ev')
        self.assertEqual(reading(rows,stamp,columns),('marked_interpolation',None))
