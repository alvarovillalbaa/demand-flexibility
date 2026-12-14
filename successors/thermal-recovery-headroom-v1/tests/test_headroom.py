import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run_headroom import Recovery
from recovery import Hour, Store
from audit_headroom import weighted_requirements


class HeadroomTests(unittest.TestCase):
    def test_exact_cap_for_a_loss_at_any_position(self):
        store = Store(Q(1),Q(1),Q(1),Q(10),Q(0),Q(0))
        rows = [Hour(Q(2),Q(1),Q(0),Q(4))]*2
        base = [Q(2)]*2
        model = Recovery(rows,base,store,Q(0),Q(2))
        self.assertEqual(model.inverse(0,20)[0],Q(3))
        cap,proof,table = model.inverse(1,20)
        self.assertEqual(cap,Q(4))
        self.assertEqual(weighted_requirements(rows,base,store,cap,1,Q(2),0),Q(0))
        self.assertEqual(model.slack(cap,proof),Q(0))
        for tape in ({0},{1},set()):
            witness = model.dispatch(table,tape,1)
            self.assertEqual(witness["store_path_kWh_th"][-1],Q(2))
        self.assertIsNone(model.inverse(2,20)[0])


if __name__=="__main__":
    unittest.main()
