"""Independent combinatorial SRM references and noncausal integrity boundaries."""
import math
import unittest
from decimal import Decimal,localcontext

from app.admin_api.pwa_learning_loop_analysis import _srm, allocation_integrity


class AllocationIntegrityTests(unittest.TestCase):
    def test_small_counts_match_an_independent_integer_binomial_reference(self):
        for n in range(1,121):
            for c in set((0,1,n//4,n//2,n-1,n)):
                if not 0<=c<=n:
                    continue
                expected=min(1,2*sum(math.comb(n,k) for k in range(min(c,n-c)+1))/2**n)
                result=_srm(c,n-c)
                self.assertAlmostEqual(result['p_value'],expected,places=11,msg=(n,c))
                self.assertEqual(result['mismatch'],expected<.001)

    def test_sparse_balanced_symmetry_and_threshold_have_no_minimum_sample_win(self):
        self.assertFalse(_srm(0,0)['checked'])
        self.assertIsNone(_srm(0,0)['p_value'])
        self.assertEqual(_srm(1,1)['p_value'],1)
        self.assertFalse(_srm(0,10)['mismatch'])
        self.assertTrue(_srm(0,11)['mismatch'])
        self.assertEqual(_srm(10,31)['p_value'],_srm(31,10)['p_value'])

    def test_large_tail_does_not_overflow_or_emit_an_exact_zero(self):
        result=_srm(0,1000000)
        self.assertTrue(result['mismatch'])
        self.assertTrue(result['p_value_is_upper_bound'])
        self.assertGreater(result['p_value'],0)
        self.assertLess(result['p_value'],.001)
        self.assertEqual(_srm(500000,500000)['p_value'],1)

    def test_tail_is_summed_before_machine_underflow_is_classified(self):
        n,k=10000,3100
        coefficient=total=1
        for i in range(k):
            coefficient=coefficient*(n-i)//(i+1)
            total+=coefficient
        with localcontext() as ctx:
            ctx.prec=50
            reference=float(Decimal(2*total)/Decimal(2**n))
        result=_srm(k,n-k)
        self.assertEqual(result['p_value'],reference)
        self.assertFalse(result['p_value_is_upper_bound'])

    def test_invalid_counts_are_rejected(self):
        for pair in ((True,1),(-1,1),(1.5,2),('1',2)):
            with self.assertRaises(ValueError):
                _srm(*pair)

    def test_pooled_balance_cannot_hide_a_cohort_mismatch_or_invalid_membership(self):
        groups={arm:{cohort:{'assigned':0} for cohort in ('new','existing')} for arm in ('control','treatment')}
        groups['control']['new']['assigned']=20
        groups['treatment']['existing']['assigned']=20
        report=allocation_integrity(groups,invalid_assignments=0)
        self.assertFalse(report['overall']['mismatch'])
        self.assertTrue(report['investigate'])
        for key in ('efficacy','commercial_uplift','shipping_decision'):
            self.assertIsNone(report[key])
        self.assertEqual(report['status'],'UNCALIBRATED')
        for arm in groups.values():
            for cohort in arm.values():
                cohort['assigned']=1
        self.assertFalse(allocation_integrity(groups,invalid_assignments=0)['investigate'])
        self.assertTrue(allocation_integrity(groups,invalid_assignments=1)['investigate'])
