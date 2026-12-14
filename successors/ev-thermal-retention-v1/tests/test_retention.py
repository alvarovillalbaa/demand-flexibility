from fractions import Fraction as Q
import unittest

from audit_retention import bernstein_upper, exact_range
from continuum import closing, diff, interval_lower, peak
from run_retention import repair_test, upper


class ContinuumTests(unittest.TestCase):
    def test_retention_samples_can_miss_a_positive_closing_margin(self):
        base=[Q(2)]*3
        extra=[Q(-1),Q(5,8),Q(-3,32)]
        moved=[x+y for x,y in zip(base,extra)]
        result=closing(base,moved,8)
        self.assertEqual(result["status"],"refuted")
        self.assertTrue(Q(1,4)<result["retention"]<Q(3,8))

    def test_bernstein_verifies_nonpositive_between_endpoints(self):
        coeff=(-Q(1,4),Q(1),Q(-1))
        base=[Q(2)]*3
        moved=[x+y for x,y in zip(base,reversed(coeff))]
        result=closing(base,moved,8)
        self.assertEqual(result["status"],"certified")
        for k,n in result["cells"]:
            self.assertLessEqual(bernstein_upper(coeff,Q(k,2**n),Q(k+1,2**n)),0)

    def test_peak_certifies_every_opening_for_same_hour_dominance(self):
        base=[Q(2)]*24
        moved=[Q(1),*base[1:]]
        self.assertEqual(peak(base,moved,0,Q(4),4,upper)["status"],"certified")
        self.assertEqual(peak(base,[Q(3),*base[1:]],0,Q(4),4,upper)["status"],"refuted")

    def test_horner_has_exact_independent_interval_implementation(self):
        coeff=diff([Q(2),Q(6)],[Q(1)],Q(1,2))
        self.assertEqual(interval_lower(coeff,Q(1,9),Q(2,3)),exact_range(coeff,Q(1,9),Q(2,3))[0])

    def test_repair_brackets_first_proved_failure(self):
        def evaluate(i):
            return None,{"gross":{"closing":{"status":"certified" if i<=3 else "refuted"}}}
        steps,next_proof=repair_test(evaluate,6)
        self.assertEqual(steps,3)
        self.assertEqual(next_proof["gross"]["closing"]["status"],"refuted")
