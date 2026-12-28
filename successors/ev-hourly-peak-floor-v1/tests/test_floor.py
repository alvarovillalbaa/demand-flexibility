from fractions import Fraction as Q
from itertools import product
import unittest

from audit_floor import check_cells, polygon_halfplanes
from peak_floor import bound


class FloorTests(unittest.TestCase):
    def test_conditioning_on_current_recorded_state_recovers_negative_margin(self):
        limits = (Q(5, 8), Q(7, 8))
        polygon = [(Q(2), Q(1)), (Q(3), Q(3))]
        result = bound(polygon, limits, [Q(0), Q(14)], 1)
        self.assertEqual(max(r["upper_kW2"] for r in result), Q(-5, 8))

    def test_chord_and_halfplane_checks_on_reachable_polygon(self):
        base = list(map(Q, [4, 1, 7, 2]))
        alt = list(map(Q, [2, 3, 0, 1]))
        opening = (Q(0), Q(6))
        rates = (Q(5, 8), Q(7, 8))
        from audit_peak import all_prefix_hulls
        polygon = all_prefix_hulls(base[:2], alt[:2], opening, rates)[-1]
        rows = bound(polygon, rates, base, 2)
        edges = polygon_halfplanes(polygon, alt[:2], base[:2], opening, rates)
        exact = check_cells(polygon, edges, rows, base, 2, rates)
        self.assertEqual(exact, max(r["upper_kW2"] for r in rows))
        for z, schedule in product(opening, product(rates, repeat=4)):
            a = b = z
            for r, x, y in zip(schedule[:2], alt[:2], base[:2], strict=True):
                a, b = r*a+(1-r)*x, r*b+(1-r)*y
            tail = [b]
            for r, heat in zip(schedule[2:], base[2:], strict=True):
                tail.append(r*tail[-1]+(1-r)*heat)
            self.assertLessEqual(a-max(tail), exact)


if __name__ == "__main__":
    unittest.main()
