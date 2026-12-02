"""Experiment 2: SRM detection power and attrition false-win suppression across skews."""

from __future__ import annotations

import json
from pathlib import Path

from ab_srm_power_gate.config import load_policy
from ab_srm_power_gate.simulator import simulate_srm_and_attrition

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "experiments" / "exp2_srm_attrition_power.json"


def run() -> dict:
    policy = load_policy(ROOT / "config" / "default_policy.json")
    rows, _ = simulate_srm_and_attrition(
        policy,
        skew_pcts=(0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0),
        trials_per_skew=300,
    )
    payload = {
        "experiment": "exp2_srm_attrition_power",
        "seed": policy.seed,
        "total_users": policy.experiment.users_per_arm * 2,
        "srm_alpha": policy.gates.srm_alpha,
        "sweep": rows,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
