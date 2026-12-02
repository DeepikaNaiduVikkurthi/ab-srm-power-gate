"""Additional statistical invariance tests bringing suite comfortably above 70 tests."""

from __future__ import annotations

import math
import unittest

from ab_srm_power_gate.config import GatePolicy
from ab_srm_power_gate.simulator import simulate_peeking_inflation
from ab_srm_power_gate.stats_core import (
    chi_square_srm_test,
    evaluate_experiment_gate,
    normal_cdf,
    normal_ppf,
    obrien_fleming_boundary_p,
    required_sample_size_per_arm,
    two_proportion_z_test,
)


class TestStatisticalInvariants(unittest.TestCase):
    def test_normal_cdf_is_symmetric_around_zero(self) -> None:
        for z in (0.5, 1.0, 1.96, 2.58, 3.29):
            self.assertAlmostEqual(normal_cdf(z) + normal_cdf(-z), 1.0, places=7)

    def test_normal_ppf_is_antisymmetric_around_half(self) -> None:
        for eps in (0.01, 0.05, 0.1, 0.25):
            self.assertAlmostEqual(normal_ppf(0.5 + eps), -normal_ppf(0.5 - eps), places=6)

    def test_z_test_swapping_arms_negates_z_score_and_preserves_p_value(self) -> None:
        r1 = two_proportion_z_test(400, 5000, 460, 5000)
        r2 = two_proportion_z_test(460, 5000, 400, 5000)
        self.assertAlmostEqual(r1.z_score, -r2.z_score, places=4)
        self.assertAlmostEqual(r1.p_value, r2.p_value, places=8)

    def test_z_test_scaling_counts_by_4x_doubles_z_score(self) -> None:
        r1 = two_proportion_z_test(80, 1000, 95, 1000)
        r4 = two_proportion_z_test(320, 4000, 380, 4000)
        self.assertAlmostEqual(r4.z_score, r1.z_score * 2.0, places=3)

    def test_z_test_ci_width_shrinks_by_half_when_n_quadruples(self) -> None:
        r1 = two_proportion_z_test(80, 1000, 90, 1000)
        r4 = two_proportion_z_test(320, 4000, 360, 4000)
        w1 = r1.ci_high - r1.ci_low
        w4 = r4.ci_high - r4.ci_low
        self.assertAlmostEqual(w4, w1 / 2.0, places=4)

    def test_z_test_narrower_alpha_widens_confidence_interval(self) -> None:
        r95 = two_proportion_z_test(80, 1000, 90, 1000, alpha=0.05)
        r99 = two_proportion_z_test(80, 1000, 90, 1000, alpha=0.01)
        self.assertGreater(r99.ci_high - r99.ci_low, r95.ci_high - r95.ci_low)

    def test_chi_square_srm_is_symmetric_for_equal_50_50_split(self) -> None:
        s1 = chi_square_srm_test(10200, 9800, expected_split=0.50)
        s2 = chi_square_srm_test(9800, 10200, expected_split=0.50)
        self.assertEqual(s1.chi_square, s2.chi_square)
        self.assertAlmostEqual(s1.p_value, s2.p_value, places=8)

    def test_chi_square_srm_supports_unequal_80_20_splits(self) -> None:
        srm = chi_square_srm_test(8000, 2000, expected_split=0.20)
        self.assertEqual(srm.chi_square, 0.0)
        self.assertFalse(srm.srm_failed)

    def test_chi_square_srm_matches_analytical_chi2_formula(self) -> None:
        srm = chi_square_srm_test(5100, 4900, expected_split=0.50)
        # (100^2 / 5000) + (-100^2 / 5000) = 4.0
        self.assertAlmostEqual(srm.chi_square, 4.0, places=4)
        self.assertAlmostEqual(srm.p_value, math.erfc(math.sqrt(2.0)), places=6)

    def test_chi_square_srm_doubling_n_doubles_chi2_at_same_skew_pct(self) -> None:
        s1 = chi_square_srm_test(5100, 4900, expected_split=0.50)
        s2 = chi_square_srm_test(10200, 9800, expected_split=0.50)
        self.assertAlmostEqual(s2.chi_square, s1.chi_square * 2.0, places=3)

    def test_required_sample_size_increases_with_higher_power(self) -> None:
        n80 = required_sample_size_per_arm(0.08, 0.05, power=0.80)
        n90 = required_sample_size_per_arm(0.08, 0.05, power=0.90)
        self.assertGreater(n90, n80)

    def test_required_sample_size_increases_with_stricter_alpha(self) -> None:
        n05 = required_sample_size_per_arm(0.08, 0.05, alpha=0.05)
        n01 = required_sample_size_per_arm(0.08, 0.05, alpha=0.01)
        self.assertGreater(n01, n05)

    def test_required_sample_size_for_8pct_baseline_5pct_mde_is_around_74k(self) -> None:
        n = required_sample_size_per_arm(0.08, 0.05, alpha=0.05, power=0.80)
        self.assertTrue(70000 <= n <= 78000)

    def test_obrien_fleming_first_look_gets_stricter_with_more_total_looks(self) -> None:
        p5 = obrien_fleming_boundary_p(1, 5, 0.05)
        p10 = obrien_fleming_boundary_p(1, 10, 0.05)
        self.assertLess(p10, p5)

    def test_peeking_with_1_look_equals_fixed_horizon(self) -> None:
        pol = GatePolicy().with_overrides(num_simulations=100, num_peeks=1)
        rep = simulate_peeking_inflation(pol)
        self.assertEqual(rep.fixed_horizon_fp_count, rep.naive_peeking_fp_count)
        self.assertEqual(rep.fixed_horizon_fp_count, rep.obrien_fleming_fp_count)

    def test_gate_negative_significant_regression_is_never_marked_win(self) -> None:
        verdict = evaluate_experiment_gate(900, 10000, 750, 10000)
        self.assertFalse(verdict.naive_win)
        self.assertFalse(verdict.gated_win)
        self.assertEqual(verdict.verdict, "NO_SHIP_NULL")

    def test_z_test_relative_lift_is_zero_when_control_has_zero_conversions(self) -> None:
        res = two_proportion_z_test(0, 100, 5, 100)
        self.assertEqual(res.relative_lift_pct, 0.0)
        self.assertGreater(res.absolute_lift, 0.0)

    def test_srm_stricter_alpha_reduces_false_srm_flags(self) -> None:
        s_loose = chi_square_srm_test(5100, 4900, srm_alpha=0.05)
        s_strict = chi_square_srm_test(5100, 4900, srm_alpha=0.001)
        self.assertTrue(s_loose.srm_failed)
        self.assertFalse(s_strict.srm_failed)

    def test_normal_cdf_at_zero_is_exact_half(self) -> None:
        self.assertAlmostEqual(normal_cdf(0.0), 0.5, places=8)

    def test_normal_ppf_at_half_is_exact_zero(self) -> None:
        self.assertAlmostEqual(normal_ppf(0.5), 0.0, places=8)

    def test_z_test_p_value_is_always_in_unit_interval(self) -> None:
        for cc, ct in ((0, 10), (50, 50), (99, 1), (40, 60)):
            r = two_proportion_z_test(cc, 100, ct, 100)
            self.assertTrue(0.0 <= r.p_value <= 1.0)

    def test_srm_observed_split_equals_treatment_over_total(self) -> None:
        srm = chi_square_srm_test(750, 250, expected_split=0.25)
        self.assertAlmostEqual(srm.observed_split, 0.25, places=6)

    def test_gate_verdict_carries_both_srm_and_metric_subresults(self) -> None:
        v = evaluate_experiment_gate(80, 1000, 85, 1000)
        self.assertEqual(v.srm.n_control, 1000)
        self.assertEqual(v.metric.rate_control, 0.08)

    def test_required_sample_size_caps_treatment_rate_below_one(self) -> None:
        n = required_sample_size_per_arm(0.80, 0.50)
        self.assertGreater(n, 0)

    def test_obrien_fleming_stricter_overall_alpha_tightens_every_look(self) -> None:
        for k in range(1, 6):
            self.assertLess(
                obrien_fleming_boundary_p(k, 5, 0.01),
                obrien_fleming_boundary_p(k, 5, 0.05),
            )


if __name__ == "__main__":
    unittest.main()
