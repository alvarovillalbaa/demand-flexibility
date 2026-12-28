from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint_kernel import Independent, mapped_heat, projected_cold_edge
from joint_source import HERE, CERT, REFUSE, UNKNOWN, admit, classify, record, primary
from run import allocate, bracket


class JointForcingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = record.load(HERE/'protocol.json')
        cls.card,cls.profiles,cls.old,cls.exact,cls.thresholds,_,_ = admit(cls.p)

    def test_projection_optimizes_outdoor_edge_at_fixed_hold(self):
        total,offset = Q(5,4),Q(3,20)
        result = []
        for path in self.p['allocation_paths']:
            ro,rg = allocate(total,path)
            lo = max(Q(0),offset/Q(2,5)-(1-rg))
            hi = min(1-ro,offset/Q(2,5))
            explicit = min(Q(8)-2*(ro+x) for x in (lo,hi))
            formula = projected_cold_edge(Q(8),Q(2),Q(2,5),ro,offset)
            self.assertEqual(formula,explicit)
            result.append(formula)
        self.assertEqual(result,sorted(result,reverse=True))

    def test_two_independent_predecessors_and_single_report_edges(self):
        engine = Independent(self.card,128)
        row = next(r for r in self.profiles['heating-mild-box']['rows'] if Q(r['outdoor_halfwidth_K']))
        target = [(Q(-1,10),Q(8,10)),(Q(9,10),Q(13,10))]
        cap,step = Q(2,5),Q(1,10)
        for total in (Q(0),Q(1,2),Q(1),Q(5,4)):
            for path in self.p['allocation_paths']:
                pair = allocate(total,path)
                result = mapped_heat(target,self.card,row,cap,step,pair)
                self.assertEqual(result,engine.heat(target,row,cap,step,'joint',pair))
                if total>=1 and path!='equal':
                    channel = record.OUTDOOR if path=='best_outdoor' else record.GAIN
                    self.assertEqual(result,primary.heat_set(target,self.card,row,cap,step,channel,total-1))

    def test_known_roles_and_unknown_band(self):
        counts = Counter(m for _,m,_,_ in classify(self.old,self.exact))
        self.assertEqual(counts['JOINT_NUMERIC'],6)
        self.assertEqual(len(self.thresholds),25)
        self.assertEqual(bracket(lambda x:CERT if x<=2 else REFUSE if x>=5 else UNKNOWN,0,8),(2,5))
