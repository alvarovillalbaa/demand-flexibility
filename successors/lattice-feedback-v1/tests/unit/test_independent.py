"""T1 independent arithmetic and T2 complete finite-event game checks."""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import audit
import independent
import kernel
import record
import study
from test_kernel import card, row


def inside(pieces, value):
    return any(lo <= value <= hi for lo, hi in pieces)


def event_scan(target, z, plant, inputs, cap, quantum):
    """Exact T2 cell decomposition;no union/erosion predecessor is called."""
    o, w, g, v = [Q(inputs[key]) for key in ['outdoor_c', 'outdoor_halfwidth_K', 'internal_kw', 'internal_halfwidth_kw']]
    olo, ohi, glo, ghi = o-w, o+w, g-v, g+v
    commands = [k*quantum for k in range((plant.maximum_heat/quantum).__floor__()+1)
                if plant.power(ohi, k*quantum) <= cap]
    cuts = {olo, ohi} | {point for point in plant.x if olo < point < ohi}
    for q in commands:
        if q > 0 and plant.power(olo, q) > cap:
            at = plant.threshold(q, cap)
            if olo < at < ohi:
                cuts.add(at)
        for interval in target:
            for boundary in interval:
                for gain in [glo, ghi]:
                    at = plant.target+(boundary-z-gain-q)/plant.H
                    if olo < at < ohi:
                        cuts.add(at)
    ordered = sorted(cuts)
    probes = ordered+[(a+b)/2 for a, b in zip(ordered, ordered[1:])]
    for outdoor in probes:
        admitted = [q for q in commands if plant.power(outdoor, q) <= cap]
        gain_cuts = {glo, ghi}
        for q in admitted:
            for interval in target:
                for boundary in interval:
                    at = boundary-z+plant.H*(plant.target-outdoor)-q
                    if glo < at < ghi:
                        gain_cuts.add(at)
        values = sorted(gain_cuts)
        gains = values+[(a+b)/2 for a, b in zip(values, values[1:])]
        if not all(any(inside(target, z-plant.H*(plant.target-outdoor)+gain+q) for q in admitted) for gain in gains):
            return False
    return True


def fixture():
    source = {**card(), 'initial_temperature_c': '1', 'C_kwh_K': '100', 'dt_h': '1', 'checkpoint_indices': [2, 4]}
    forcing = {'rows': [{**row(gain_half='0.05'), 'index': j} for j in range(4)]}
    case = {'case_id': 'invented-feedback', 'profile_id': 'invented-profile', 'mode': 'commit_all_heat',
            'epsilon_c': '0.1', 'parent_status': 'invented_available', 'parent_cap_upper_kw': '1.22',
            'parent_wrapper_sha256': '0'*64, 'physical_asset_id': 'T2-unit-only', 'control_variable': 'T2-useful-heat'}
    errors = [Q(0), Q(1, 1048576)]
    plant = independent.Engine(source)
    finer = independent.coefficients(independent.signed_decay(), plant.H)
    primary = independent.coefficients(kernel.decay(), plant.H)
    result = record.pack(study.role(case, forcing, source, 'capped', Q(1, 10), errors, kernel.decay()))
    return source, forcing, case, errors, plant, primary, finer, result


class IndependentArithmeticControls(unittest.TestCase):
    def test_event_union_merges_touching_points_without_filling_holes(self):
        self.assertEqual(independent.canonical([(0, 1), (1, 2), (3, 3)]), [(Q(0), Q(2)), (Q(3), Q(3))])
        self.assertFalse(independent.contained([(Q(0), Q(3))], [(Q(0), Q(2)), (Q(3), Q(3))]))

    def test_direct_power_binary_search_checks_all_hardware_branches(self):
        plant, source = independent.Engine(card()), card()
        for outdoor in map(Q, ['0', '0.5', '1', '2']):
            for cap in map(Q, ['0.02', '0.22', '1.22', '10', '13']):
                for quantum in map(Q, ['0.001', '0.1', '1']):
                    self.assertEqual(plant.maximum_index(outdoor, cap, quantum),
                                     (kernel.physical_heat_limit(source, outdoor, cap)/quantum).__floor__())

    def test_primary_and_independent_decay_cells_agree(self):
        fine = independent.signed_decay()
        a = kernel.decay()
        self.assertTrue(a[0] <= fine[0] <= fine[1] <= a[1])
        self.assertLess(fine[1]-fine[0], Q(1, 2**190))

    def test_outdoor_action_events_use_direct_midpoint_limits(self):
        plant = independent.Engine(card())
        self.assertEqual(plant.regions(row(outdoor_half='1'), Q('1.22'), Q(1)),
                         [(Q(0), Q(1), 1), (Q(1), Q(2), 2)])

    def test_two_dimensional_continuous_game_matches_exact_event_cells(self):
        source, inputs = card(), row(outdoor_half='0.1', gain_half='0.01')
        plant = independent.Engine(source)
        targets = [[(Q(0), Q(1))], [(Q(0), Q(1, 4)), (Q(1), Q(5, 4))],
                   [(Q(-3, 4), Q(-1, 2)), (Q(0), Q(1, 4)), (Q(1, 2), Q(3, 4))]]
        for target in targets:
            first, _ = kernel.predecessor_heat_coordinate(target, source, inputs, Q('1.22'), Q(1), False)
            second, _ = plant.heat_predecessor(target, inputs, Q('1.22'), Q(1), False)
            accepted = refused = 0
            for z in map(Q, ['-2', '-1', '-0.875', '-0.5', '0', '0.125', '0.5', '1', '1.125', '2']):
                expected = event_scan(target, z, plant, inputs, Q('1.22'), Q(1))
                self.assertEqual(inside(first, z), expected)
                self.assertEqual(inside(second, z), expected)
                accepted += expected
                refused += not expected
            self.assertGreater(accepted, 0)
            self.assertGreater(refused, 0)

    def test_independent_translation_limit_does_not_fill_holes(self):
        with self.assertRaises(independent.ResourceLimit):
            independent.actions([(Q(0), Q(1, 10))], Q(1), 100, limit=10)


class CompleteProofControls(unittest.TestCase):
    def test_invented_whole_horizon_is_reconstructed_and_finer_checked(self):
        _, forcing, case, errors, plant, primary, finer, result = fixture()
        counts = audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)
        self.assertEqual(counts['primary_transition_sets'], 12)
        self.assertEqual(counts['finer_local_inclusions'], 12)
        self.assertEqual(counts['retained_node_sets'], 15)

    def test_forged_inner_node_is_refused(self):
        _, forcing, case, errors, plant, primary, finer, result = fixture()
        result['inner'][0]['proof']['nodes'][0] = [['-100', '100']]
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)

    def test_substituting_a_different_controller_midpoint_is_refused(self):
        _, forcing, case, errors, plant, primary, finer, result = fixture()
        result['inner'][0]['proof']['coefficients']['nu_mid'] = '1'
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)

    def test_false_source_cap_is_refused(self):
        _, forcing, case, errors, plant, primary, finer, result = fixture()
        result['event_cap_kw'] = '13'
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)

    def test_missing_node_is_refused(self):
        _, forcing, case, errors, plant, primary, finer, result = fixture()
        result['outer']['nodes'].pop()
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)

    def test_exact_grid_hold_has_a_separate_analytic_audit(self):
        source, forcing, case, errors, plant, primary, finer, _ = fixture()
        case['epsilon_c'] = '0'
        for value in forcing['rows']:
            value['internal_halfwidth_kw'] = '0'
        result = record.pack(study.role(case, forcing, source, 'capped', Q(1, 10), errors, kernel.decay()))
        self.assertTrue(all(branch['status'] == 'CERTIFIED_FINITE_LATTICE_POLICY' for branch in result['inner']))
        self.assertIsNone(result['outer'])
        counts = audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)
        self.assertEqual(counts['exact_recovery_roles'], 1)

    def test_rational_box_obstruction_is_independently_checked(self):
        source, forcing, case, errors, plant, primary, finer, _ = fixture()
        case['epsilon_c'] = '0'
        result = record.pack(study.role(case, forcing, source, 'capped', Q(1, 10), errors, kernel.decay()))
        self.assertTrue(all(branch['status'] == 'CERTIFIED_IDEAL_LATTICE_OBSTRUCTION' for branch in result['inner']))
        audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)
        result['exact_recovery']['forcing_witness']['internal_kw'] = '100'
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)

    def test_positive_band_cannot_be_refuted_with_an_exact_only_argument(self):
        source, forcing, case, errors, plant, primary, finer, _ = fixture()
        exact_case = dict(case, epsilon_c='0')
        result = record.pack(study.role(exact_case, forcing, source, 'capped', Q(1, 10), errors, kernel.decay()))
        result['epsilon_c'] = case['epsilon_c']
        with self.assertRaises(AssertionError):
            audit.verify_role(result, case, forcing, plant, 'capped', Q(1, 10), errors, primary, finer)


if __name__ == '__main__':
    unittest.main()
