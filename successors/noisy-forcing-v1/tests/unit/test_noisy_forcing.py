from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import independent
import primary
import record
import study


class NoisyForcingTests(unittest.TestCase):
    def setUp(self):
        self.card = {'H_kw_K': '1', 'checkpoint_temperature_c': '1', 'initial_temperature_c': '1',
                     'temperature_min_c': '1/2', 'temperature_max_c': '3/2', 'checkpoint_indices': [176, 192],
                     'cop_source_c': ['0', '1/4', '1'], 'cop_at_supply': ['1', '2', '5/2'],
                     'control_kw': '1/50', 'active_aux_kw': '1/5', 'hp_max_kw': '4', 'backup_max_kw': '3',
                     'flow_max_kg_s': '1', 'water_cp_kj_kg_K': '4', 'supply_c': '35', 'return_c': '30'}
        self.row = {'outdoor_c': '1/2', 'outdoor_halfwidth_K': '1/2',
                    'internal_kw': '1/2', 'internal_halfwidth_kw': '1/2'}
        self.boxes = [(Q(0), Q(7, 5)), (Q(12, 5), Q(4))]
        self.p = primary.Engine(self.card, 128)
        self.a = independent.Engine(self.card, 128)

    def sets(self, pieces, row, cap, step, fraction):
        signals = (record.GAIN, record.OUTDOOR)
        got = [primary.heat_set(pieces, self.card, row, cap, step, s, fraction) for s in signals]
        self.assertEqual(got, [self.a.heat(pieces, row, cap, step, s, fraction) for s in signals])
        return got

    def test_zero_noise_agrees_with_original_exact_report(self):
        saved = sys.modules['record']
        try:
            sys.modules['record'] = record.old
            old = record.old.module('_noisy_forcing_exact_control', record.PARENT/'primary.py')
        finally:
            sys.modules['record'] = saved
        cap, step = Q(61, 50), Q(2)
        self.assertEqual(self.sets(self.boxes, self.row, cap, step, Q(0)),
                         [old.heat_set(self.boxes, self.card, self.row, cap, step, s)
                          for s in (record.GAIN, record.OUTDOOR)])

    def test_complete_uncertainty_agrees_with_commitment(self):
        target = [(Q(0), Q(9, 4)), (Q(4), Q(8))]
        cap, step = Q(61, 50), Q(2)
        expected = primary.full.predecessor_heat_coordinate(target, self.card, self.row, cap, step, True)[0]
        self.assertTrue(expected)
        for r in (Q(1), Q(3)):
            self.assertEqual(self.sets(target, self.row, cap, step, r), [expected, expected])

    def test_bounded_error_can_remove_strict_outdoor_advantage(self):
        gain, out = self.sets(self.boxes, self.row, Q(61, 50), Q(2), Q(0))
        self.assertTrue(study.subset(gain, out))
        self.assertNotEqual(gain, out)
        higher = self.sets(self.boxes, self.row, Q(61, 50), Q(2), Q(1, 2))
        self.assertEqual(higher[0], higher[1])
        self.assertTrue(all(study.subset(a, b) for a, b in zip(higher, (gain, out))))

    def test_unequal_widths_use_the_selected_report_error(self):
        row = {**self.row, 'internal_halfwidth_kw': '1/8'}
        gain, out = self.sets([(Q(0), Q(4, 5)), (Q(3), Q(19, 5))], row, Q(13), Q(1, 10), Q(1, 4))
        self.assertEqual(gain, [])
        self.assertTrue(out)

    def test_a_posterior_cannot_cross_target_holes(self):
        target = [(Q(0), Q(1, 3)), (Q(2, 3), Q(1))]
        self.assertEqual(self.sets(target, self.row, Q(13), Q(1), Q(1, 4)), [[], []])

    def test_selector_accepts_clipped_reports_and_rejects_impossible_reports(self):
        row = {'outdoor_c': '1/20', 'outdoor_halfwidth_K': '1/20',
               'internal_kw': '1/20', 'internal_halfwidth_kw': '1/20'}
        for signal in (record.GAIN, record.OUTDOOR):
            arguments = ([(Q(-1, 250), Q(1, 250))], row, Q(2), Q(1), signal, Q(1, 2), Q(0), Q(1, 1048576))
            self.assertEqual(self.p.select(*arguments, Q(-1, 40)), Q(1))
            with self.assertRaisesRegex(ValueError, 'empty posterior'):
                self.p.select(*arguments, Q(-1, 10))

    def test_state_enclosures_agree(self):
        self.assertEqual(self.p.coeff, self.a.coeff)
        for signal in (None, record.GAIN, record.OUTDOOR):
            for inner, error in ((True, Q(1, 1048576)), (False, Q(0))):
                args = ([(Q(-1, 20), Q(1, 20))], self.row, Q(2), Q(1), signal, Q(1, 4), inner, error)
                self.assertEqual(self.p.state(*args), self.a.state(*args))

    def test_real_source_domain_and_first_numeric_role(self):
        protocol = record.load(record.HERE/'protocol.json')
        exact, card, profiles, old = record.source(protocol)
        self.assertEqual(len(old), 576)
        self.assertEqual({(Q(r['outdoor_halfwidth_K']), Q(r['internal_halfwidth_kw']))
                          for p in profiles.values() for r in p['rows']}, {(Q(0), Q(0)), (Q(1), Q(1, 5))})
        for a, b in zip(old, exact['rows'], strict=True):
            if b['method'] == 'NUMERIC_BOTH_CHANNELS':
                result = study.role(primary.Engine(card, 128), profiles, a, b, protocol, primary.ResourceLimit)
                self.assertTrue(all(level['complete'] for level in result['levels']))
                break
        else:
            self.fail('no numeric role in the matched source')


if __name__ == '__main__':
    unittest.main()
