"""Authored algebra, information and actuator controls before source classification."""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import audit
import model
import record


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=record.source();cls.card=cls.source['card'];cls.inp=record.load(record.HERE/'inputs.json')

    def trial(self,durations,offsets):
        return {'id':'authored','durations_h':durations,'equilibrium_offsets_K':offsets}

    def forcing(self,outdoor='10',gain='0',wo='0',wg='0',index=72):
        return {'case_id':'authored','rows':[{'index':index,'outdoor_c':outdoor,'internal_kw':gain,'outdoor_halfwidth_K':wo,'internal_halfwidth_kw':wg}]}

    def case(self,mode='observe_current',epsilon='0',cap='13'):
        return {'case_id':'authored','profile_id':'authored','mode':mode,'epsilon_c':epsilon,'parent_status':'authored','parent_cap_upper_kw':cap}

    def test_01_uniform_hold(self):
        r=model.normal_form(self.trial(['1/4','1/4'],['0','0']),Q(1,25))
        self.assertTrue(r['exact_recovery_by_independence']);self.assertEqual(len(r['exponential_terms']),3)

    def test_02_nonuniform_hold(self):
        t=self.trial(['1/10','3/10','1/2'],['0','0','0'])
        self.assertEqual(model.normal_form(t,Q(1,25)),audit.normal(t,Q(1,25)))

    def test_03_opposite_offsets_do_not_cancel(self):
        r=model.normal_form(self.trial(['1/4','1/4'],['1','-1']),Q(1,25))
        self.assertEqual([x['coefficient'] for x in r['exponential_terms']],[-1,2,-1]);self.assertFalse(r['exact_recovery_by_independence'])

    def test_04_single_hold(self):
        r=model.normal_form(self.trial(['1/7'],['2']),Q(1,25))
        self.assertEqual(r['nonzero_coefficients'],2);self.assertFalse(r['exact_recovery_by_independence'])

    def test_05_repeated_offsets_still_nonzero(self):
        t=self.trial(['1/6','1/3','1/2'],['1','1','1']);r=model.normal_form(t,Q(1,25))
        self.assertEqual(r,audit.normal(t,Q(1,25)));self.assertEqual(r['nonzero_coefficients'],2)

    def test_06_tiny_excursion_not_rounded(self):
        r=model.normal_form(self.trial(['1/100','99/100'],['1/'+str(10**50),'0']),Q(1,25))
        self.assertFalse(r['exact_recovery_by_independence']);self.assertFalse(r['quantitative_error_lower_bound_claimed'])

    def test_07_invalid_durations(self):
        for d in ['0','-1']:
            with self.assertRaises(ValueError):model.normal_form(self.trial([d],['1']),Q(1,25))

    def test_08_invalid_rate_and_shape(self):
        for rate in [Q(0),Q(-1)]:
            with self.assertRaises(ValueError):model.normal_form(self.trial(['1'],['0']),rate)
        with self.assertRaises(ValueError):model.normal_form(self.trial(['1'],[]),Q(1,25))

    def test_09_surrogate_99(self):
        r=record.pack(model.surrogate('99/100'));audit.surrogate_control(r,'99/100')
        self.assertTrue(Q(r['true_endpoint_error_K'][0])>0);self.assertEqual(r['surrogate_endpoint_error_exact'],'0')

    def test_10_surrogate_999(self):
        r=record.pack(model.surrogate('999/1000'));audit.surrogate_control(r,'999/1000')
        self.assertTrue(Q(r['true_endpoint_error_K'][1])<0);self.assertFalse(r['physical_decoder_implementation_claimed'])

    def test_11_zero_heat_standby(self):
        self.assertEqual(model.electricity(self.card,Q(10),Q(0)),Q('0.02'))
        self.assertEqual(audit.heat_budget(self.card,Q(10),Q('0.02')),0)

    def test_12_tiny_heat_active_auxiliary(self):
        self.assertGreater(model.electricity(self.card,Q(10),Q(1,10**30)),Q('0.22'))
        self.assertEqual(audit.heat_budget(self.card,Q(10),Q('0.21')),0)

    def test_13_hp_and_backup_boundary(self):
        c=model.cop(self.card,Q(10));a=model.electricity(self.card,Q(10),Q(16));b=model.electricity(self.card,Q(10),Q(17))
        self.assertEqual(a,Q('0.22')+16/c);self.assertEqual(b-a,1)
        self.assertEqual(audit.heat_budget(self.card,Q(10),b),17)
        self.assertIsNone(model.electricity(self.card,Q(10),Q(23)))

    def test_14_heating_only_obstruction(self):
        r=model.hold_profile(self.card,self.forcing('30','0'))[0]
        self.assertLess(r['required_heat_min_kw'],0);self.assertFalse(r['heat_hold_possible']);self.assertIsNone(r['cold_corner_electric_kw'])

    def test_15_corner_and_budget_independence(self):
        f=self.forcing('6.5','0.5','1','0.2');r=model.hold_profile(self.card,f)
        self.assertEqual(r,audit.quarters(self.card,f));P=r[0]['cold_corner_electric_kw'];q=r[0]['required_heat_max_kw']
        self.assertEqual(audit.heat_budget(self.card,Q('5.5'),P),q)
        self.assertGreater(q,audit.heat_budget(self.card,Q('5.5'),P-Q(1,1000)))

    def test_16_current_observation_allows_hold(self):
        rows=model.hold_profile(self.card,self.forcing('6.5','0.5','1','0.2'));case=self.case()
        a=model.role(case,rows,'capped',self.inp);self.assertEqual(a,audit.classify(case,rows,'capped',self.inp,self.card));self.assertEqual(a['status'],'EXACT_HOLD_ADMITTED')

    def test_17_event_commitment_with_later_recourse(self):
        rows=model.hold_profile(self.card,self.forcing('6.5','0.5','1','0.2'));case=self.case('commit_event_heat')
        a=model.role(case,rows,'capped',self.inp);self.assertEqual(a,audit.classify(case,rows,'capped',self.inp,self.card))
        self.assertEqual(a['information_conflict_indices'],[72]);self.assertEqual(a['first_obstruction']['type'],'INFORMATION_CONFLICT')
        rows[0]['index']=80;self.assertEqual(model.role(case,rows,'capped',self.inp)['status'],'EXACT_HOLD_ADMITTED')

    def test_18_positive_band_and_missing_cap(self):
        rows=model.hold_profile(self.card,self.forcing());case=self.case('commit_all_heat','1/10',None)
        self.assertEqual(model.role(case,rows,'capped',self.inp)['status'],'PARENT_ROLE_UNAVAILABLE')
        self.assertEqual(model.role(case,rows,'baseline_13kw',self.inp)['status'],'NOT_APPLICABLE_POSITIVE_BAND')

    def test_19_source_data_only_intake(self):
        self.assertEqual((len(self.source['cases']),len(self.source['profiles']),self.source['source_raw_files']),(72,6,25))
        self.assertEqual(self.source['source_decoded_bytes'],15016033)
        self.assertEqual(sum(c['parent_status']=='full_cap_infeasible' for c in self.source['cases']),6)

    def test_20_cop_units_and_electric_cap_witness(self):
        self.assertEqual(model.cop(self.card,Q(-10)),Q('2.4'));self.assertEqual(model.cop(self.card,Q(0)),Q('2.9'))
        self.assertEqual(model.cop(self.card,Q(0)),audit.cop(self.card,Q(0)))
        rows=model.hold_profile(self.card,self.forcing('10'));case=self.case(cap='0.02')
        r=model.role(case,rows,'capped',self.inp);self.assertEqual(r,audit.classify(case,rows,'capped',self.inp,self.card));self.assertEqual(r['electric_cap_failure_indices'],[72])


if __name__=='__main__':unittest.main()
