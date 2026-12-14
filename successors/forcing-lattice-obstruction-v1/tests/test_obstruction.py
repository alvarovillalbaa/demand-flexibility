from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze import lattice_limit


def covers_toy_sweep(width, sweep):
    """Form a finite command union and test the sweep at and between endpoints."""
    if width < 0:
        return False
    intervals = [(Q(k), k+width) for k in range(-4, 5)]
    marks = sorted({Q(0), sweep, *(x for pair in intervals for x in pair if 0 <= x <= sweep)})
    probes = [*marks, *((a+b)/2 for a,b in zip(marks, marks[1:]))]
    return all(any(a <= x <= b for a,b in intervals) for x in probes)


class LatticeObstructionTests(unittest.TestCase):
    def test_independent_gap_and_touch_controls(self):
        # The sweep extends beyond one interval whenever there is a positive gap.
        for w in (Q(-1, 4), Q(0), Q(1, 4), Q(3, 4), Q(1), Q(5, 4)):
            for s in (Q(1, 4), Q(1), Q(7, 4)):
                self.assertEqual(covers_toy_sweep(w, s), w >= 1 or w >= s)

    def test_subtract_exact_lattice_penalty(self):
        spread = {'ratio_lower': Q(99, 100), 'ratio_upper': Q(199, 200),
                  'visible_heat_width_kw': Q(2, 5)}
        self.assertEqual(lattice_limit(spread, Q(1, 10)),
                         {'lower': Q(74, 100), 'upper': Q(149, 200), 'lattice_penalty': Q(1, 4)})
        self.assertIsNone(lattice_limit({**spread, 'ratio_upper': Q(1)}, Q(1, 10)))
