"""Property tests for normal CDF/PPF, z-test, SRM chi-square, O'Brien-Fleming, and power."""

from __future__ import annotations

import unittest

from ab_srm_power_gate.stats_core import (
    chi_square_srm_test,
    evaluate_experiment_gate,
    normal_cdf,
    normal_ppf,
    obrien_fleming_boundary_p,
    required_sample_size_per_arm,
    two_proportion_z_test,
)


class TestStatsCore(unittest.TestCase):
    def test_normal_cdf_and_ppf_are_inverses_across_tails_and_center(self) -> None:
        for p in (0.001, 0.01, 0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975, 0.99, 0.999):
            z = normal_ppf(p)
            self.assertAlmostEqual(normal_cdf(z), p, places=6)

    def test_normal_ppf_matches_known_95pct_critical_value(self) -> None:
        self.assertAlmostEqual(normal_ppf(0.975), 1.959964, places=4)
        self.assertAlmostEqual(normal_ppf(0.025), -1.959964, places=4)

    def test_normal_ppf_rejects_out_of_range_probabilities(self) -> None:
        with self.assertRaises(ValueError):
            normal_ppf(0.0)
        with self.assertRaises(ValueError):
            normal_ppf(1.0)

    def test_two_proportion_z_test_equal_rates_gives_zero_z_and_p_one(self) -> None:
        res = two_proportion_z_test(80, 1000, 80, 1000)
        self.assertEqual(res.z_score, 0.0)
        self.assertAlmostEqual(res.p_value, 1.0, places=6)
        self.assertEqual(res.absolute_lift, 0.0)
        self.assertLess(res.ci_low, 0.0)
        self.assertGreater(res.ci_high, 0.0)

    def test_two_proportion_z_test_handles_zero_conversions_gracefully(self) -> None:
        res = two_proportion_z_test(0, 100, 0, 100)
        self.assertEqual(res.z_score, 0.0)
        self.assertEqual(res.p_value, 1.0)

    def test_two_proportion_z_test_detects_clear_lift(self) -> None:
        res = two_proportion_z_test(800, 10000, 920, 10000)
        self.assertGreater(res.z_score, 2.5)
        self.assertLess(res.p_value, 0.01)
        self.assertAlmostEqual(res.relative_lift_pct, 15.0, places=2)

    def test_two_proportion_z_test_rejects_invalid_counts(self) -> None:
        with self.assertRaises(ValueError):
            two_proportion_z_test(10, 0, 10, 100)
        with self.assertRaises(ValueError):
            two_proportion_z_test(105, 100, 10, 100)

    def test_chi_square_srm_exact_split_gives_zero_chi2_and_p_one(self) -> None:
        srm = chi_square_srm_test(10000, 10000, expected_split=0.50)
        self.assertEqual(srm.chi_square, 0.0)
        self.assertAlmostEqual(srm.p_value, 1.0, places=6)
        self.assertFalse(srm.srm_failed)

    def test_chi_square_srm_catches_severe_traffic_mismatch(self) -> None:
        srm = chi_square_srm_test(10500, 9500, expected_split=0.50, srm_alpha=0.001)
        self.assertGreater(srm.chi_square, 40.0)
        self.assertLess(srm.p_value, 1e-10)
        self.assertTrue(srm.srm_failed)

    def test_chi_square_srm_rejects_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            chi_square_srm_test(0, 0)
        with self.assertRaises(ValueError):
            chi_square_srm_test(100, 100, expected_split=1.0)

    def test_obrien_fleming_boundaries_increase_monotonically_across_looks(self) -> None:
        bounds = [obrien_fleming_boundary_p(k, 10, 0.05) for k in range(1, 11)]
        for prev, nxt in zip(bounds, bounds[1:]):
            self.assertLess(prev, nxt)
        self.assertLess(bounds[0], 1e-6)
        self.assertLess(bounds[-1], 0.05)

    def test_obrien_fleming_single_and_small_look_counts_work(self) -> None:
        self.assertAlmostEqual(obrien_fleming_boundary_p(1, 1, 0.05), 0.05, places=4)
        self.assertLess(
            obrien_fleming_boundary_p(1, 3, 0.05),
            obrien_fleming_boundary_p(3, 3, 0.05),
        )
        self.assertLess(
            obrien_fleming_boundary_p(1, 5, 0.05),
            obrien_fleming_boundary_p(5, 5, 0.05),
        )

    def test_obrien_fleming_rejects_invalid_look_or_alpha(self) -> None:
        with self.assertRaises(ValueError):
            obrien_fleming_boundary_p(0, 5, 0.05)
        with self.assertRaises(ValueError):
            obrien_fleming_boundary_p(6, 5, 0.05)
        with self.assertRaises(ValueError):
            obrien_fleming_boundary_p(1, 5, 0.6)

    def test_required_sample_size_increases_as_mde_shrinks(self) -> None:
        n_10 = required_sample_size_per_arm(0.08, 0.10)
        n_05 = required_sample_size_per_arm(0.08, 0.05)
        self.assertGreater(n_05, n_10 * 3)
        with self.assertRaises(ValueError):
            required_sample_size_per_arm(0.0, 0.05)
        with self.assertRaises(ValueError):
            required_sample_size_per_arm(0.08, 0.0)

    def test_evaluate_experiment_gate_blocks_fake_win_when_srm_fails(self) -> None:
        verdict = evaluate_experiment_gate(800, 10000, 820, 9200)
        self.assertTrue(verdict.srm.srm_failed)
        self.assertTrue(verdict.naive_win)
        self.assertFalse(verdict.gated_win)
        self.assertEqual(verdict.verdict, "BLOCKED_SRM")

    def test_evaluate_experiment_gate_ships_clean_balanced_win(self) -> None:
        verdict = evaluate_experiment_gate(800, 10000, 910, 10000)
        self.assertFalse(verdict.srm.srm_failed)
        self.assertTrue(verdict.gated_win)
        self.assertEqual(verdict.verdict, "SHIP_WIN")

    def test_evaluate_experiment_gate_returns_no_ship_on_null(self) -> None:
        verdict = evaluate_experiment_gate(800, 10000, 805, 10000)
        self.assertEqual(verdict.verdict, "NO_SHIP_NULL")


if __name__ == "__main__":
    unittest.main()
