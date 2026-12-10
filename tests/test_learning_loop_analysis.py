"""Independent combinatorial SRM references and noncausal integrity boundaries."""
import math
import importlib.util
from pathlib import Path
import subprocess
import sys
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


CALIBRATION = Path(__file__).resolve().parents[1]/"openspec/changes/unified-learning-loop-experiment/audit/calibration.py"
spec = importlib.util.spec_from_file_location("loop_calibration", CALIBRATION)
calibration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibration)


class CalibrationRehearsalTests(unittest.TestCase):
    def row(self, x=0, y=0, eligible=None, purchased=None):
        return dict(cohort="existing", x=x, y=y, eligible=eligible, purchased=purchased)

    def test_covariance_and_contrast_match_hand_calculated_accounts(self):
        rows = [self.row(0, 0), self.row(2, 1)]
        profile = calibration.baseline(rows)["existing"]
        self.assertEqual(profile["baseline_variance"], 2)
        self.assertEqual(profile["outcome_variance"], .5)
        self.assertEqual(profile["covariance"], 1)
        self.assertEqual(profile["theta_candidate"], .5)
        rows = [self.row(y=y) for y in (0, 2, 1, 3)]
        self.assertEqual(calibration.contrast(rows, [0, 0, 1, 1], 0), (1, 2))

    def test_missing_baseline_and_synthetic_aa_cannot_approve_activation(self):
        result = calibration.report(trials=20, seed=7)
        self.assertEqual(result["source"], "synthetic_only")
        self.assertEqual(result["status"], "UNCALIBRATED")
        for key in ("efficacy", "commercial_uplift", "shipping_decision"):
            self.assertIsNone(result[key])
        self.assertGreater(len(result["activation_conditions"]), 0)
        self.assertFalse(result["injected_srm"]["balanced"]["mismatch"])
        self.assertTrue(result["injected_srm"]["one_arm"]["mismatch"])
        self.assertTrue(result["injected_srm"]["opposing_new"]["mismatch"])
        self.assertEqual(result["aa"], calibration.aa_rehearsal(calibration.synthetic_accounts(), trials=20, seed=7))

    def test_empty_sparse_and_constant_accounts_keep_inference_unavailable(self):
        for rows in ([], [self.row()], [self.row() for _ in range(10)]):
            result = calibration.report({"schema_version": 1, "accounts": rows}, trials=4)
            for estimator in result["aa"]["estimators"].values():
                self.assertEqual(estimator["overall"]["usable"], 0)
                self.assertIsNone(estimator["overall"]["rate"])
            self.assertTrue(all(x["unadjusted_normal_mde_days"] is None for x in result["sensitivity"]["learning"]))

    def test_unknown_and_zero_purchases_do_not_get_normal_precision(self):
        for purchased, bounds in ((None, [0, 1]), (0, [0, 0])):
            result = calibration.sensitivity([self.row(eligible=True, purchased=purchased) for _ in range(20)])
            self.assertIsNone(result["purchase"]["normal_mde_at_input_size"])
            self.assertEqual(result["purchase"]["missing_bounds"], bounds)
        rows = [self.row(eligible=True, purchased=i % 2) for i in range(100)]
        self.assertGreater(calibration.sensitivity(rows)["purchase"]["normal_mde_at_input_size"], 0)

    def test_private_input_refuses_identity_extra_fields_and_invalid_observations(self):
        for change in ({"user_id": "private-canary"}, {"x": True}, {"y": 8}, {"x": -1},
                       {"eligible": False, "purchased": 1}, {"purchased": float("nan")}):
            row = {**self.row(), **change}
            with self.assertRaises(ValueError):
                calibration.accounts({"schema_version": 1, "accounts": [row]})
        with self.assertRaises(ValueError):
            calibration.accounts({"schema_version": True, "accounts": []})

    def test_cli_refuses_public_output_before_reading_any_private_input(self):
        process = subprocess.run([sys.executable, str(CALIBRATION), "--baseline", "/missing-private-baseline",
                                  "--output", "/tmp/public-loop-report.json"], capture_output=True, text=True)
        self.assertEqual(process.returncode, 2)
        self.assertIn("Output must stay", process.stderr)
        self.assertNotIn("Traceback", process.stderr)
