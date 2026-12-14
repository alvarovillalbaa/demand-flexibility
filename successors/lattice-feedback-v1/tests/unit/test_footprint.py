"""T2 invented full-horizon proof footprint;no original case is synthesized."""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import kernel
import record
import study


class FootprintControls(unittest.TestCase):
    def test_five_invented_192_quarter_roles_fit_bounded_records(self):
        card = {'cop_source_c': ['-10', '0', '10', '20'], 'cop_at_supply': ['2', '3', '4', '5'],
                'control_kw': '0.02', 'active_aux_kw': '0.20', 'hp_max_kw': '16', 'backup_max_kw': '6',
                'flow_max_kg_s': '2', 'water_cp_kj_kg_K': '4.18', 'supply_c': '35', 'return_c': '30',
                'C_kwh_K': '5', 'H_kw_K': '0.2', 'dt_h': '0.25', 'initial_temperature_c': '20',
                'checkpoint_temperature_c': '20', 'temperature_min_c': '19.5', 'temperature_max_c': '20.5',
                'checkpoint_indices': [176, 192]}
        forcing = {'rows': [{'index': j, 'outdoor_c': '7', 'outdoor_halfwidth_K': '1',
                             'internal_kw': '1', 'internal_halfwidth_kw': '0.2'} for j in range(192)]}
        case = {'case_id': 'invented-footprint', 'profile_id': 'invented-constant-cold', 'mode': 'commit_all_heat',
                'epsilon_c': '0.02', 'parent_status': 'invented_available', 'parent_cap_upper_kw': '0.5',
                'parent_wrapper_sha256': '0'*64, 'physical_asset_id': 'T2-only', 'control_variable': 'T2-heat'}
        sizes = []
        for mode, step in [('commit_all_heat', Q(1, 1000)), ('commit_all_heat', Q(1, 100)),
                           ('commit_all_heat', Q(1, 10)), ('commit_all_heat', Q(1)), ('observe_current', Q(1))]:
            result = study.role(dict(case, mode=mode), forcing, card, 'capped', step,
                                [Q(0), Q(1, 1048576)], kernel.decay())
            sizes.append(len(record.encoded(result)))
            self.assertEqual(len(result['inner']), 2)
            self.assertEqual(len(result['outer']['nodes']), 193)
            self.assertTrue(all(len(branch['proof']['nodes']) == 193 for branch in result['inner']))
        self.assertLess(max(sizes), 1048576)
        print(record.encoded({'T2_invented_footprint_roles': 5, 'canonical_role_bytes': sizes,
                              'original_source_cases_synthesized': 0}).decode(), end='')


if __name__ == '__main__':
    unittest.main()
