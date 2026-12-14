from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import comparison
import independent
import primary
import record


class PartialForcingTests(unittest.TestCase):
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

    def sets(self, pieces, cap, step):
        got = [primary.heat_set(pieces, self.card, self.row, cap, step, channel)
               for channel in (record.GAIN, record.OUTDOOR)]
        self.assertEqual(got, [self.a.partial(pieces, self.row, cap, step, channel)
                               for channel in (record.GAIN, record.OUTDOOR)])
        return got

    def test_equal_widths_still_allow_strict_outdoor_advantage(self):
        gain, out = self.sets(self.boxes, Q(61, 50), Q(2))
        self.assertTrue(comparison.subset(gain, out))
        self.assertFalse(any(lo <= 1 <= hi for lo, hi in gain))
        self.assertTrue(any(lo <= 1 <= hi for lo, hi in out))

    def test_saturating_cap_two_channels_equal(self):
        gain, out = self.sets(self.boxes, Q(13), Q(2))
        self.assertEqual(gain, out)

    def test_connected_cold_set_two_channels_equal(self):
        gain, out = self.sets([(Q(0), Q(4))], Q(61, 50), Q(2))
        self.assertTrue(gain)
        self.assertEqual(gain, out)

    def test_hidden_interval_cannot_cross_a_hole(self):
        gain, out = self.sets([(Q(0), Q(1, 3)), (Q(2, 3), Q(1))], Q(13), Q(1))
        self.assertEqual((gain, out), ([], []))

    def test_selector_respects_hidden_range_and_cold_cap(self):
        row = {'outdoor_c': '1/20', 'outdoor_halfwidth_K': '1/20',
               'internal_kw': '1/20', 'internal_halfwidth_kw': '1/20'}
        for channel in (record.OUTDOOR, record.GAIN):
            with self.subTest(channel=channel):
                heat = self.p.select([(Q(-1, 500), Q(1, 500))], row, Q(2), Q(1), channel,
                                     Q(0), Q(1, 1048576), Q(0))
                self.assertEqual(heat, 1)
                with self.assertRaises(ValueError):
                    self.p.select([(Q(-1, 500), Q(1, 500))], row, Q(2), Q(1), channel, Q(0), Q(0), Q(1))

    def test_independent_state_arithmetic_both_paddings(self):
        self.assertEqual(self.a.coeff, self.p.coeff)
        for channel in (record.OUTDOOR, record.GAIN, None):
            for inner, error in ((True, Q(1, 1048576)), (False, Q(0))):
                args = ([(Q(-1, 20), Q(1, 20))], self.row, Q(2), Q(1), channel, inner, error)
                self.assertEqual(self.a.state(*args), self.p.state(*args))

    def test_original_observation_timing_is_retained(self):
        self.assertIsNone(comparison.new_order('observe_current', 75, record.GAIN))
        for j in (71, 80, 175, 191):
            self.assertIsNone(comparison.new_order('commit_event_heat', j, record.OUTDOOR))
            self.assertEqual(comparison.new_order('commit_all_heat', j, record.OUTDOOR), record.OUTDOOR)
        for j in (72, 79):
            self.assertEqual(comparison.new_order('commit_event_heat', j, record.GAIN), record.GAIN)
