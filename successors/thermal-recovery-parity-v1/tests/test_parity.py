from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run_parity import blend, evaluate_stock, probe
from recovery import Hour, Store
from audit_energy import check_cover


class ParityTests(unittest.TestCase):
    def test_blended_path_preserves_on_off_auxiliary_cost(self):
        rows = [Hour(Q(1),Q(2),Q(0),Q(2))]*2
        store = Store(Q(1),Q(1),Q(1),Q(3),Q(1,10),Q(3,10))
        smooth = evaluate_stock(rows,store,[Q(1),Q(1),Q(1)])
        switched = evaluate_stock(rows,store,[Q(1),Q(0),Q(1)])
        middle = blend(rows,store,Q(21,20),smooth,switched)
        self.assertEqual(middle["produced_heat_kW"],[Q(1,2),Q(3,2)])
        self.assertEqual(sum(middle["electrical_path_kW"]),Q(8,5))

        plan = {"maximum_on_off_splits":20}
        status,proof = probe(plan,rows,store,Q(21,20),Q(1),Q(1),Q(3,2),[smooth,switched])
        self.assertEqual(status,"excluded")
        self.assertEqual(check_cover(plan,proof,rows,store,Q(21,20),Q(1),Q(1))[0],Q(8,5))
        status,proof = probe(plan,rows,store,Q(13,10),Q(1),Q(1),Q(3,2),[smooth,switched])
        self.assertEqual((status,proof["energy_kWh"]),("attained",Q(7,5)))
