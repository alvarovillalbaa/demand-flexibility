"""T2 exclusive-first-attempt and complete-header controls;no source solve."""
import copy
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import audit
import record
import study


def report_fixture():
    protocol = record.load(record.HERE/'protocol.json')
    value = {'status': 'PASS', 'version': record.VERSION, 'freeze_sha256': 'a'*64,
             'source_study_sha256': 'b'*64, 'source_contract_sha256': 'c'*64,
             'counts': {'source_contracts': 72, 'source_profiles': 6, 'role_queries': 576, 'decoder_variants': 1152,
                        'status_counts': {'PARENT_ROLE_UNAVAILABLE': 1152}, 'positive_band_outer_kernel_records': 0,
                        'positive_band_inner_kernel_records': 0, 'exact_recovery_roles': 0},
             'tape': {}, 'state_decoder_error_K': protocol['state_decoder_error_K'], 'source_raw_files_reopened': 25,
             'all_original_caps_bands_and_information_preserved': True, 'physical_validation': False,
             'new_measurements': 0, 'energy_savings_established': False, 'optimal_policy_or_cap': False,
             'finite_policy_capture_executed': False, 'native_or_consumer_admission': False,
             'operating_authority': 'none', 'limits': protocol['limits']}
    return value, protocol


class FirstAttemptControls(unittest.TestCase):
    def test_development_protocol_refuses_before_claim_or_source_io(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            with patch.object(record, 'HERE', base), patch.object(record, 'checked', return_value={'status': 'development'}), patch.object(record, 'source') as source:
                with self.assertRaises(AssertionError):
                    study.run('invented', 'capture')
                source.assert_not_called()
                self.assertFalse((base/'results').exists())

    def test_existing_claim_refuses_without_loading_or_replacing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            claim = base/'results/capture-claim.json'
            record.write(claim, {'existing': 'invented first attempt'})
            before = claim.read_bytes()
            with patch.object(record, 'HERE', base), patch.object(record, 'checked', return_value={}), patch.object(record, 'source') as source:
                with self.assertRaises(FileExistsError):
                    study.run('invented', 'capture')
                source.assert_not_called()
                self.assertEqual(claim.read_bytes(), before)

    def test_source_failure_retains_exclusive_claim_and_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            with patch.object(record, 'HERE', base), patch.object(record, 'checked', return_value={}), patch.object(record, 'source', side_effect=ValueError('invented source refusal')):
                with self.assertRaises(ValueError):
                    study.run('invented', 'capture')
            self.assertTrue((base/'results/capture-claim.json').exists())
            failure = record.load(base/'results/capture-failure.json')
            self.assertEqual((failure['complete_roles'], failure['error_type']), (0, 'ValueError'))
            self.assertFalse((base/'results/study.json').exists())


class HeaderControls(unittest.TestCase):
    def test_complete_invented_header_is_not_a_source_claim(self):
        value, protocol = report_fixture()
        audit.header(value, protocol, 'a'*64)

    def test_missing_role_and_extra_empirical_claim_refuse(self):
        value, protocol = report_fixture()
        for mutate in [lambda x: x['counts'].update(role_queries=575), lambda x: x.update(calibrated_sensor_precision=True)]:
            fake = copy.deepcopy(value)
            mutate(fake)
            with self.assertRaises(AssertionError):
                audit.header(fake, protocol, 'a'*64)

    def test_physical_energy_and_deferred_capture_promotions_refuse(self):
        value, protocol = report_fixture()
        for key in ['physical_validation', 'energy_savings_established', 'finite_policy_capture_executed', 'native_or_consumer_admission']:
            fake = copy.deepcopy(value)
            fake[key] = True
            with self.assertRaises(AssertionError):
                audit.header(fake, protocol, 'a'*64)

    def test_coherent_missing_status_mass_refuses(self):
        value, protocol = report_fixture()
        value['counts']['status_counts']['PARENT_ROLE_UNAVAILABLE'] -= 2
        with self.assertRaises(AssertionError):
            audit.header(value, protocol, 'a'*64)


if __name__ == '__main__':
    unittest.main()
