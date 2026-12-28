"""T1 exact set algebra and T2 invented quantized heating games."""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import kernel


def card():
    return {'cop_source_c': ['0', '1', '2'], 'cop_at_supply': ['1', '2', '3'],
            'control_kw': '0.02', 'active_aux_kw': '0.20', 'hp_max_kw': '16', 'backup_max_kw': '6',
            'flow_max_kg_s': '2', 'water_cp_kj_kg_K': '4.18', 'supply_c': '35', 'return_c': '30',
            'H_kw_K': '1', 'checkpoint_temperature_c': '1', 'temperature_min_c': '0', 'temperature_max_c': '2'}


def row(outdoor='1', outdoor_half='0', gain='0', gain_half='0'):
    return {'outdoor_c': outdoor, 'outdoor_halfwidth_K': outdoor_half,
            'internal_kw': gain, 'internal_halfwidth_kw': gain_half}


def contains(intervals, value):
    return any(lo <= value <= hi for lo, hi in intervals)


def direct_observed_gain_test(target, z, source, cap, step, inputs):
    """Independent finite-event coverage over a continuous gain interval."""
    outdoor = Q(inputs['outdoor_c'])
    assert Q(inputs['outdoor_halfwidth_K']) == 0
    gain, half = Q(inputs['internal_kw']), Q(inputs['internal_halfwidth_kw'])
    lo, hi = gain-half, gain+half
    maximum = (kernel.physical_heat_limit(source, outdoor, cap)/step).__floor__()
    H, T = Q(source['H_kw_K']), Q(source['checkpoint_temperature_c'])
    events = {lo, hi}
    for left, right in target:
        for k in range(maximum+1):
            for boundary in [left, right]:
                at = boundary-z+H*(T-outdoor)-k*step
                if lo <= at <= hi:
                    events.add(at)
    ordered = sorted(events)
    probes = ordered+[(a+b)/2 for a, b in zip(ordered, ordered[1:])]
    return all(any(contains(target, z-H*(T-outdoor)+g+k*step) for k in range(maximum+1)) for g in probes)


class SetControls(unittest.TestCase):
    def test_touching_closed_intervals_merge_and_holes_remain(self):
        self.assertEqual(kernel.union([(2, 3), (0, 1), (1, 2), (4, 4)]), [(Q(0), Q(3)), (Q(4), Q(4))])

    def test_numeric_string_order_is_not_lexical(self):
        self.assertEqual(kernel.union([('2', '10')]), [(Q(2), Q(10))])

    def test_intersection_retains_boundary_points(self):
        self.assertEqual(kernel.intersect([(Q(0), Q(1))], [(Q(1), Q(2))]), [(Q(1), Q(1))])

    def test_continuous_forcing_interior_hole_refuses(self):
        target = [(Q(0), Q(1)), (Q(2), Q(3))]
        self.assertTrue(contains(target, Q(0)) and contains(target, Q(3)))
        self.assertFalse(contains(kernel.erode_shifts(target, Q(-3), Q(0)), Q(0)))

    def test_empty_erosion_is_not_kept_as_reversed_interval(self):
        self.assertEqual(kernel.erode_shifts([(Q(0), Q(1))], Q(-1), Q(1)), [])

    def test_exact_command_translates_match_point_membership(self):
        target = [(Q(0), Q(1, 4)), (Q(1), Q(3, 2))]
        translated = kernel.translate_commands(target, Q(1, 2), 4)
        for j in range(-20, 20):
            z = Q(j, 8)
            self.assertEqual(contains(translated, z), any(contains(target, z+k*Q(1, 2)) for k in range(5)))

    def test_connected_translate_shortcut_is_exact(self):
        self.assertEqual(kernel.translate_commands([(Q(0), Q(1))], Q(1), 10000), [(Q(-10000), Q(1))])

    def test_component_and_translation_limits_refuse_without_filling_gaps(self):
        with self.assertRaises(kernel.ResourceLimit):
            kernel.union([(0, 0), (1, 1)], maximum=1)
        with self.assertRaises(kernel.ResourceLimit):
            kernel.translate_commands([(Q(0), Q(1, 10))], Q(1), 100, limit=10)

    def test_directed_state_grid_preserves_inclusions(self):
        source = [(Q(-1, 3), Q(2, 3))]
        inner, outer = kernel.rounded(source, 3, True), kernel.rounded(source, 3, False)
        self.assertTrue(outer[0][0] <= source[0][0] <= inner[0][0] <= inner[0][1] <= source[0][1] <= outer[0][1])


class HeatAndInformationControls(unittest.TestCase):
    def test_positive_heat_pays_active_auxiliary_discontinuity(self):
        source = card()
        self.assertEqual(kernel.electrical_power(source, Q(1), Q(0)), Q('0.02'))
        self.assertGreater(kernel.electrical_power(source, Q(1), Q(1, 10**9)), Q('0.22'))
        self.assertEqual(kernel.physical_heat_limit(source, Q(1), Q('0.22')), 0)

    def test_direct_electricity_certifies_each_lattice_ceiling(self):
        source = card()
        for o in map(Q, [0, 1, 2]):
            for cap in map(Q, ['0.02', '0.22', '1.22', '10', '13']):
                ceiling = kernel.physical_heat_limit(source, o, cap)
                self.assertLessEqual(kernel.electrical_power(source, o, ceiling), cap)
                if ceiling < Q(22):
                    self.assertGreater(kernel.electrical_power(source, o, ceiling+Q(1, 1000)), cap)

    def test_exact_outdoor_threshold_and_below_limit(self):
        source = card()
        point = kernel.outdoor_threshold(source, Q(2), Q('1.22'))
        self.assertEqual(point, Q(1))
        self.assertEqual(kernel.electrical_power(source, point, Q(2)), Q('1.22'))
        self.assertGreater(kernel.electrical_power(source, point-Q(1, 100), Q(2)), Q('1.22'))
        self.assertIsNone(kernel.outdoor_threshold(source, Q(23), Q(13)))

    def test_outdoor_partition_keeps_left_limit_at_warm_threshold(self):
        regions = kernel.outdoor_regions(card(), row(outdoor_half='1'), Q('1.22'), Q(1))
        self.assertEqual(regions, [(Q(0), Q(1), 1), (Q(1), Q(2), 2)])

    def test_committed_and_observed_quantifiers_are_distinct(self):
        source, inputs = card(), row(gain_half='0.5')
        target = [(Q(0), Q(1))]
        observed, _ = kernel.predecessor_heat_coordinate(target, source, inputs, Q('1.22'), Q(1), False)
        committed, _ = kernel.predecessor_heat_coordinate(target, source, inputs, Q('1.22'), Q(1), True)
        self.assertTrue(contains(observed, Q(0)))
        self.assertFalse(contains(committed, Q(0)))

    def test_observed_continuous_union_matches_independent_event_scan(self):
        source, inputs = card(), row(gain_half='0.5')
        cases = [[(Q(0), Q(1))], [(Q(0), Q(1, 4)), (Q(1), Q(5, 4))], [(Q(-1), Q(-1, 2)), (Q(1, 2), Q(2))]]
        for target in cases:
            result, _ = kernel.predecessor_heat_coordinate(target, source, inputs, Q('1.22'), Q(1), False)
            for j in range(-16, 17):
                z = Q(j, 8)
                self.assertEqual(contains(result, z), direct_observed_gain_test(target, z, source, Q('1.22'), Q(1), inputs))

    def test_zero_width_outdoor_is_not_approached_from_an_absent_region(self):
        self.assertEqual(kernel.outdoor_regions(card(), row(), Q('1.22'), Q(1)), [(Q(1), Q(1), 2)])

    def test_scaled_targets_handle_negative_bounds(self):
        target, gamma = [(Q(-1), Q(2))], (Q(1), Q(2))
        self.assertEqual(kernel.scaled_target(target, gamma, True), [(Q(-1, 2), Q(1))])
        self.assertEqual(kernel.scaled_target(target, gamma, False), [(Q(-1), Q(2))])

    def test_decoder_erosion_is_conservative_on_exact_decay_fixture(self):
        source, inputs = card(), row()
        coeff = kernel.coefficients((Q(1, 2), Q(1, 2)), Q(1))
        target = [(Q(-1, 2), Q(1, 2))]
        ideal, _ = kernel.state_predecessor(target, coeff, source, inputs, Q('1.22'), Q(1, 2), False, True, Q(0), 64)
        finite, _ = kernel.state_predecessor(target, coeff, source, inputs, Q('1.22'), Q(1, 2), False, True, Q(1, 100), 64)
        self.assertEqual(kernel.intersect(ideal, finite), finite)


class FeedbackControls(unittest.TestCase):
    def test_positive_and_signed_exponential_enclosures_agree(self):
        lo, hi = kernel.decay()
        term = total = Q(1)
        for n in range(1, 129):
            term *= -Q(1, 100)/n
            total += term
        lower = total+term*(-Q(1, 100))/129
        self.assertTrue(lo <= lower <= total <= hi)

    def test_unknown_mode_and_invalid_decay_refuse(self):
        with self.assertRaises(ValueError):
            kernel.committed_at('future_tape', 1)
        with self.assertRaises(ValueError):
            kernel.coefficients((Q(1), Q(1)), Q(1))

    def test_source_commitment_is_local_to_current_revelation(self):
        self.assertFalse(kernel.committed_at('commit_event_heat', 71))
        self.assertTrue(kernel.committed_at('commit_event_heat', 72))
        self.assertTrue(kernel.committed_at('commit_event_heat', 79))
        self.assertFalse(kernel.committed_at('commit_event_heat', 80))
        self.assertTrue(kernel.committed_at('commit_all_heat', 191))

    def test_feedback_corrects_a_state_error_that_a_hold_policy_cannot(self):
        source, inputs = card(), row()
        coeff = kernel.coefficients((Q(1, 2), Q(1, 2)), Q(1))
        target = [(Q(-1, 100), Q(1, 100))]
        chosen = kernel.select_reported_heat(target, coeff, source, inputs, Q('1.22'), Q(1, 4),
                                            Q(0), -Q(1, 4), False,
                                            {'outdoor_c': '1', 'internal_kw': '0'})
        self.assertEqual(chosen['heat_kw'], Q(1, 4))
        self.assertTrue(contains(target, -Q(1, 8)+chosen['heat_kw']/2))
        self.assertFalse(contains(target, -Q(1, 8)))

    def test_selector_refuses_information_leak_or_missing_observation(self):
        source, inputs = card(), row()
        coeff = kernel.coefficients((Q(1, 2), Q(1, 2)), Q(1))
        args = ([(Q(-1), Q(1))], coeff, source, inputs, Q('1.22'), Q(1, 2), Q(0), Q(0))
        with self.assertRaises(ValueError):
            kernel.select_reported_heat(*args, True, {'outdoor_c': '1', 'internal_kw': '0'})
        with self.assertRaises(ValueError):
            kernel.select_reported_heat(*args, False)
        with self.assertRaises(ValueError):
            kernel.select_reported_heat(*args, False, {'outdoor_c': '3', 'internal_kw': '0'})

    def test_bounded_report_selector_contains_true_affine_endpoints(self):
        source, inputs = card(), row(gain_half='0.05')
        coeff = kernel.coefficients((Q(49, 100), Q(51, 100)), Q(1))
        target, error = [(Q(-1, 4), Q(1, 4))], Q(1, 100)
        for committed in [False, True]:
            inner, _ = kernel.state_predecessor(target, coeff, source, inputs, Q('1.22'), Q(1, 4),
                                                committed, True, error, 64)
            checked = 0
            for j in range(-16, 17):
                truth = Q(j, 16)
                if not contains(inner, truth):
                    continue
                for report in [truth-error, truth, truth+error]:
                    for gain in [-Q(1, 20), Q(0), Q(1, 20)]:
                        observed = None if committed else {'outdoor_c': '1', 'internal_kw': str(gain)}
                        chosen = kernel.select_reported_heat(target, coeff, source, inputs, Q('1.22'), Q(1, 4),
                                                            error, report, committed, observed)
                        for a in [Q(49, 100), Q(1, 2), Q(51, 100)]:
                            actual = a*truth+(1-a)*(gain+chosen['heat_kw'])
                            self.assertTrue(contains(target, actual))
                            checked += 1
            self.assertGreater(checked, 0)

    def test_complete_backward_fixture_keeps_both_checkpoint_nodes(self):
        source = {**card(), 'checkpoint_indices': [2, 3]}
        forcing = {'rows': [{**row(), 'index': j} for j in range(3)]}
        result = kernel.synthesize({'epsilon_c': '0.1', 'mode': 'commit_all_heat'}, forcing, source,
                                   Q('1.22'), Q(1, 4), Q(1, 100), True, 64, (Q(1, 2), Q(1, 2)))
        self.assertEqual(result['status'], 'COMPLETE')
        self.assertEqual(len(result['nodes']), 4)
        self.assertTrue(contains(result['nodes'][0], Q(0)))
        for node in [2, 3]:
            self.assertTrue(all(-Q(1, 10) <= lo <= hi <= Q(1, 10) for lo, hi in result['nodes'][node]))
        self.assertEqual([v['quarter'] for v in result['operations']], [2, 1, 0])

    def test_report_domain_and_negative_decoder_error_refuse(self):
        source, inputs = card(), row()
        coeff = kernel.coefficients((Q(1, 2), Q(1, 2)), Q(1))
        args = ([(Q(-1), Q(1))], coeff, source, inputs, Q('1.22'), Q(1, 2))
        with self.assertRaises(ValueError):
            kernel.select_reported_heat(*args, -Q(1, 100), Q(0), True)
        with self.assertRaises(ValueError):
            kernel.select_reported_heat(*args, Q(0), Q(2), True)


if __name__ == '__main__':
    unittest.main()
