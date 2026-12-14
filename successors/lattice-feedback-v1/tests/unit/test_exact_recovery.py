"""T2 invented rational forcing paths;no registered source synthesis."""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import exact_recovery
from test_kernel import card, row


def fixture(**forcing_fields):
    source = {**card(), 'initial_temperature_c': '1', 'C_kwh_K': '100', 'dt_h': '1', 'checkpoint_indices': [2, 4]}
    forcing = {'rows': [{**row(outdoor='0', **forcing_fields), 'index': j} for j in range(4)]}
    return source, forcing


class ExactRecoveryControls(unittest.TestCase):
    def test_state_independent_grid_hold_survives_decoder_error(self):
        source, forcing = fixture()
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertEqual(result['status'], 'EXACT_GRID_HOLD')
        self.assertFalse(result['state_report_used'])
        self.assertEqual([v['heat_kw'] for v in result['commands']], [Q(1)]*4)

    def test_one_off_grid_row_obstructs_every_later_rational_sequence(self):
        source, forcing = fixture()
        forcing['rows'][1]['internal_kw'] = '0.1'
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertEqual((result['status'], result['quarter'], result['checkpoint']),
                         ('IDEAL_LATTICE_EXACT_RECOVERY_OBSTRUCTION', 1, 2))
        self.assertNotEqual((result['required_hold_kw']/Q(1, 2)).denominator, 1)

    def test_gain_box_supplies_admitted_interior_rational_witness(self):
        source, forcing = fixture(gain_half='0.1')
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertEqual(result['reason'], 'OFF_GRID_HOLD')
        self.assertTrue(0 < result['forcing_witness']['internal_kw'] < Q(1, 10))

    def test_outdoor_box_supplies_admitted_interior_rational_witness(self):
        source, forcing = fixture(outdoor_half='0.1')
        for value in forcing['rows']:
            value['outdoor_c'] = '1'
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertTrue(1 < result['forcing_witness']['outdoor_c'] < Q(11, 10))

    def test_cooling_is_not_invented_to_make_a_hold(self):
        source, forcing = fixture()
        forcing['rows'][0]['outdoor_c'] = '2'
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertEqual(result['reason'], 'HOLD_OUTSIDE_PHYSICAL_ACTIONS')

    def test_terminal_failure_does_not_reset_the_earlier_checkpoint(self):
        source, forcing = fixture()
        forcing['rows'][3]['internal_kw'] = '0.1'
        result = exact_recovery.classify({}, forcing, source, Q(13), Q(1, 2))
        self.assertEqual((result['quarter'], result['checkpoint']), (3, 4))


if __name__ == '__main__':
    unittest.main()
