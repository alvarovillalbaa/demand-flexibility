"""Small authored one-sided-limit,physics and reachability controls."""
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import model
import audit

CARD={'control_kw':'.02','active_aux_kw':'.20','hp_max_kw':'16','backup_max_kw':'6','cop_source_c':['-10','10','30','65'],
      'cop_at_supply':['2.4','3.4','4.2','4.5'],'flow_max_kg_s':'2','water_cp_kj_kg_K':'4.18','supply_c':'35','return_c':'30'}


class LatticeTests(unittest.TestCase):
    def test_round_tie_up(self):self.assertEqual(model.quantize(F(1,2),F(1),2),1)
    def test_negative_clipping(self):self.assertEqual(model.quantize(F(-3),F(1),2),0)
    def test_upper_clipping(self):self.assertEqual(model.quantize(F(3),F(1),2),2)
    def test_empty_active_lattice(self):self.assertEqual(model.quantize(F(3),F(1),0),0)
    def test_standby_ceiling(self):self.assertEqual(model.heat_ceiling(CARD,F(0),F(1,50)),0)
    def test_auxiliary_jump(self):self.assertEqual(model.heat_ceiling(CARD,F(0),F(1,5)),0)
    def test_positive_heat_ceiling(self):self.assertEqual(model.heat_ceiling(CARD,F(0),F('1.22')),F('2.9'))
    def test_backup_branch(self):self.assertEqual(model.heat_ceiling(CARD,F(-10),F('9.22')),F(55,3))
    def test_nameplate(self):self.assertEqual(model.heat_ceiling(CARD,F(0),F(30)),22)
    def test_standby_refusal(self):
        with self.assertRaises(ValueError):model.heat_ceiling(CARD,F(0),F(0))
    def test_point_tie_no_false_left_limit(self):self.assertEqual(model.residual(F(1,2),F(1,2),F(1),2,False)[0],(F(1,2),F(1,2)))
    def test_left_endpoint_tie(self):self.assertEqual(model.residual(F(1,2),F(3,5),F(1),2,False)[0],(F(2,5),F(1,2)))
    def test_right_endpoint_tie(self):self.assertEqual(model.residual(F(2,5),F(1,2),F(1),2,False)[0],(F(-1,2),F(1,2)))
    def test_clipped_range(self):self.assertEqual(model.residual(F(-2),F(5),F(1),2,False)[0],(F(-3),F(2)))
    def test_committed_fixed_command(self):self.assertEqual(model.residual(F(0),F(1),F(1),2,True),((F(0),F(1)),F(1)))
    def test_separate_quantizer_limits(self):
        for a,b in [(F(1,2),F(1,2)),(F(1,2),F(3,5)),(F(2,5),F(1,2)),(F(-2),F(5)),(F(0),F(4))]:
            for m in [0,1,2,5]:
                for blind in [False,True]:self.assertEqual(model.residual(a,b,F(1),m,blind),audit.error_extrema(a,b,F(1),m,blind))
    def test_decay_finer_containment(self):
        a,b=model.decay();c,d=audit.signed_decay();self.assertTrue(a<=c<=d<=b)
    def test_exact_zero_state(self):self.assertEqual(model.evolve((F(0),F(0)),F(0),model.decay()),(F(0),F(0)))
    def test_constant_equilibrium(self):self.assertEqual(model.evolve((F(1),F(1)),F(1),model.decay()),(F(1),F(1)))
    def test_finer_state(self):
        a=model.evolve((F(-1),F(0)),F(1),model.decay());b=audit.forward((F(-1),F(0)),F(1),audit.signed_decay(),192)
        self.assertTrue(a[0]<=b[0]<=b[1]<=a[1])
    def test_closed_band_identity(self):self.assertEqual(model.gate((F(0),F(0)),(F(0),F(0)),[F(0),F(0)]),'CERTIFIED_POLICY')
    def test_refutation_direction(self):self.assertEqual(model.gate((F(-2),F(-1)),(F(1),F(2)),[F(0),F(1)]),'REFUTED_POLICY')
    def test_interval_overlap_unresolved(self):self.assertEqual(model.gate((F(-1),F(0)),(F(0),F(1)),[F(0),F(0)]),'UNRESOLVED_ARITHMETIC')
    def test_independent_heat_inequality(self):
        for cap in ['.02','.2','.22','1','5','13','30']:
            for o in ['-10','0','10','30']:
                self.assertEqual(model.heat_ceiling(CARD,F(o),F(cap)),audit.maximum_heat(CARD,F(o),F(cap)))


if __name__=='__main__':unittest.main()
