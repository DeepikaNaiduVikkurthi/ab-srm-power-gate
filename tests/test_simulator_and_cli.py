"""Property tests for peeking inflation, SRM attrition, Type-M power, and CLI gates."""

from __future__ import annotations

import io
import json
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ab_srm_power_gate.cli import main
from ab_srm_power_gate.config import GatePolicy
from ab_srm_power_gate.simulator import (
    sample_binomial,
    simulate_peeking_inflation,
    simulate_power_and_type_m,
    simulate_srm_and_attrition,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestSimulators(unittest.TestCase):
    def test_sample_binomial_handles_boundary_probabilities_and_small_n(self) -> None:
        rng = random.Random(7)
        self.assertEqual(sample_binomial(rng, 0, 0.5), 0)
        self.assertEqual(sample_binomial(rng, 50, 0.0), 0)
        self.assertEqual(sample_binomial(rng, 50, 1.0), 50)
        small = sample_binomial(rng, 20, 0.3)
        self.assertTrue(0 <= small <= 20)

    def test_peeking_inflation_is_deterministic_and_obrien_fleming_controls_alpha(self) -> None:
        pol = GatePolicy().with_overrides(num_simulations=200)
        r1 = simulate_peeking_inflation(pol)
        r2 = simulate_peeking_inflation(pol)
        self.assertEqual(r1, r2)
        self.assertGreater(r1.naive_peeking_fp_pct, r1.fixed_horizon_fp_pct * 2.0)
        self.assertLess(r1.obrien_fleming_fp_pct, r1.naive_peeking_fp_pct)

    def test_srm_attrition_power_rises_with_skew_and_suppresses_false_wins(self) -> None:
        pol = GatePolicy().with_overrides(num_simulations=100)
        rows, recs = simulate_srm_and_attrition(pol, skew_pcts=(0.0, 2.0, 5.0), trials_per_skew=80)
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(recs), 30)
        self.assertGreater(rows[2]["srm_detection_power_pct"], 95.0)
        self.assertGreater(rows[2]["naive_false_win_pct"], rows[2]["gated_false_win_pct"])

    def test_power_rises_and_type_m_exaggeration_falls_with_sample_size(self) -> None:
        pol = GatePolicy()
        res = simulate_power_and_type_m(pol, arm_sizes=(1000, 10000, 40000), trials_per_size=120)
        sw = res["sweep"]
        self.assertLess(sw[0]["empirical_power_pct"], sw[2]["empirical_power_pct"])
        self.assertGreater(sw[0]["type_m_exaggeration_ratio"], 2.0)
        self.assertLess(sw[2]["type_m_exaggeration_ratio"], sw[0]["type_m_exaggeration_ratio"])


class TestCLIAndStreamlit(unittest.TestCase):
    def test_cli_audit_compare_and_sqlite_export_return_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "ab.sqlite"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["audit", "--simulations", "60", "--compare", "--sqlite-out", str(db)])
            self.assertEqual(rc, 0)
            self.assertIn("obrien_fleming_sequential", buf.getvalue())
            self.assertTrue(db.is_file())

    def test_cli_audit_json_returns_valid_payload(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["audit", "--simulations", "50", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["peeking"]["num_simulations"], 50)

    def test_cli_check_returns_exit_2_on_srm_failure_and_0_on_balanced_arms(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_fail = main(
                [
                    "check",
                    "--conv-control", "800",
                    "--n-control", "10000",
                    "--conv-treatment", "820",
                    "--n-treatment", "9200",
                ]
            )
        self.assertEqual(rc_fail, 2)
        self.assertIn("BLOCKED_SRM", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc_ok = main(
                [
                    "check",
                    "--conv-control", "800",
                    "--n-control", "10000",
                    "--conv-treatment", "900",
                    "--n-treatment", "10000",
                ]
            )
        self.assertEqual(rc_ok, 0)
        self.assertIn("SHIP_WIN", buf2.getvalue())

    def test_cli_check_returns_exit_3_on_invalid_counts(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(
                [
                    "check",
                    "--conv-control", "500",
                    "--n-control", "100",
                    "--conv-treatment", "10",
                    "--n-treatment", "100",
                ]
            )
        self.assertEqual(rc, 3)

    def test_cli_audit_returns_exit_3_on_missing_policy(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["audit", "--policy", str(REPO_ROOT / "config" / "missing.json")])
        self.assertEqual(rc, 3)

    def test_streamlit_bundle_loader_reads_json_directory(self) -> None:
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        from app.streamlit_app import load_experiment_bundle

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "exp1.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
            self.assertEqual(load_experiment_bundle(Path(tmp)), {"exp1": {"ok": True}})


if __name__ == "__main__":
    unittest.main()
