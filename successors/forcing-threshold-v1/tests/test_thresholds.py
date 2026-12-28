from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from thresholds import CERT, REFUSE, UNKNOWN, checkpoint_limit, record, search


class ThresholdTests(unittest.TestCase):
    def test_all_certificate_and_refusal_transitions(self):
        for last_certified in range(4, 12):
            for first_refused in range(last_certified+1, 13):
                def probe(index):
                    if index <= last_certified:
                        return CERT
                    if index >= first_refused:
                        return REFUSE
                    return UNKNOWN

                self.assertEqual(search(probe, 4, 12), (last_certified, first_refused))

    def test_invalid_anchor(self):
        with self.assertRaisesRegex(ValueError, 'search endpoints'):
            search(lambda index: UNKNOWN, 4, 12)

    def test_spread_interval_with_clipped_service_band(self):
        card = {'H_kw_K': '1/5', 'checkpoint_temperature_c': '21', 'temperature_min_c': '83/4',
                'temperature_max_c': '24', 'checkpoint_indices': [0, 1]}
        forcing = [{'outdoor_halfwidth_K': '1', 'internal_halfwidth_kw': '1/5'}]
        row = {'epsilon_c': '1/2', 'mode': 'commit_all_heat'}
        gamma = (Q(1), Q(3, 2))
        expected = [{'receiving_node': 1, 'visible_heat_width_kw': Q(2, 5), 'hidden_heat_width_kw': Q(2, 5),
                     'ratio_lower': Q(1, 4), 'ratio_upper': Q(7, 8)}]
        for channel in (record.OUTDOOR, record.GAIN):
            self.assertEqual(checkpoint_limit(card, forcing, row, channel, gamma), expected)
            self.assertEqual(checkpoint_limit(card, forcing, {**row, 'mode': 'commit_event_heat'}, channel, gamma), [])
