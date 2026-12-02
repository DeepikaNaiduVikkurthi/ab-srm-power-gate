"""Property tests for GatePolicy validation, overrides, and SQLite scenario views."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ab_srm_power_gate.config import (
    ExperimentConfig,
    GatePolicy,
    GatesConfig,
    PolicyError,
    load_policy,
)
from ab_srm_power_gate.simulator import simulate_srm_and_attrition
from ab_srm_power_gate.storage import persist_srm_records, query_scenario_summary

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestPolicyValidation(unittest.TestCase):
    def test_default_policy_loads_and_validates(self) -> None:
        p = load_policy(REPO_ROOT / "config" / "default_policy.json")
        self.assertEqual(p.seed, 42)
        self.assertEqual(p.experiment.num_simulations, 500)
        self.assertEqual(p.experiment.num_peeks, 10)

    def test_missing_policy_raises_policy_error(self) -> None:
        with self.assertRaises(PolicyError):
            load_policy(REPO_ROOT / "config" / "missing.json")

    def test_malformed_json_raises_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_text("{bad", encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(p)

    def test_non_object_root_raises_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "list.json"
            p.write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(p)

    def test_non_object_section_raises_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sec.json"
            p.write_text(json.dumps({"gates": "bad"}), encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(p)

    def test_unknown_field_raises_policy_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "extra.json"
            p.write_text(json.dumps({"gates": {"nope": 1}}), encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(p)

    def test_negative_seed_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(seed=-1).validate()

    def test_invalid_num_simulations_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(experiment=ExperimentConfig(num_simulations=5)).validate()

    def test_small_users_per_arm_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(experiment=ExperimentConfig(users_per_arm=50)).validate()

    def test_invalid_baseline_rate_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(experiment=ExperimentConfig(baseline_rate=0.0)).validate()

    def test_invalid_num_peeks_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(experiment=ExperimentConfig(num_peeks=0)).validate()

    def test_invalid_expected_split_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(experiment=ExperimentConfig(expected_split=0.05)).validate()

    def test_invalid_alpha_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(gates=GatesConfig(alpha=0.5)).validate()

    def test_invalid_srm_alpha_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(gates=GatesConfig(srm_alpha=0.2)).validate()

    def test_invalid_target_power_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(gates=GatesConfig(target_power=0.3)).validate()

    def test_invalid_mde_relative_rejected(self) -> None:
        with self.assertRaises(PolicyError):
            GatePolicy(gates=GatesConfig(mde_relative=0.0)).validate()

    def test_with_overrides_preserves_original_policy(self) -> None:
        base = GatePolicy()
        mod = base.with_overrides(
            num_simulations=100, users_per_arm=2000, num_peeks=5, alpha=0.01, srm_alpha=0.005
        )
        self.assertEqual(mod.experiment.num_simulations, 100)
        self.assertEqual(mod.experiment.users_per_arm, 2000)
        self.assertEqual(mod.experiment.num_peeks, 5)
        self.assertEqual(mod.gates.alpha, 0.01)
        self.assertEqual(mod.gates.srm_alpha, 0.005)
        self.assertEqual(base.experiment.num_simulations, 500)


class TestSQLiteStorage(unittest.TestCase):
    def test_persist_and_query_scenario_summary_matches_records(self) -> None:
        pol = GatePolicy().with_overrides(num_simulations=50)
        _, recs = simulate_srm_and_attrition(pol, skew_pcts=(0.0, 4.0), trials_per_skew=20)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "ab.sqlite"
            persist_srm_records(pol, recs, db, run_id="r1")
            persist_srm_records(pol, recs, db, run_id="r1")
            rows = query_scenario_summary(db, "r1")
            self.assertEqual(len(rows), 2)
            self.assertEqual(sum(r["total_experiments"] for r in rows), len(recs))


if __name__ == "__main__":
    unittest.main()
