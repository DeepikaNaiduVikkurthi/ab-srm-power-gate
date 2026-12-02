"""Experiment 1: Sequential peeking Type I error inflation across 500 null A/A tests."""

from __future__ import annotations

import json
from pathlib import Path

from ab_srm_power_gate.config import load_policy
from ab_srm_power_gate.simulator import simulate_peeking_inflation

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "experiments" / "exp1_peeking_inflation.json"


def run() -> dict:
    policy = load_policy(ROOT / "config" / "default_policy.json")
    rep = simulate_peeking_inflation(policy)
    payload = {
        "experiment": "exp1_peeking_inflation",
        "seed": policy.seed,
        "num_simulations": rep.num_simulations,
        "users_per_arm": rep.users_per_arm,
        "num_peeks": rep.num_peeks,
        "alpha": rep.alpha,
        "fixed_horizon_fp_count": rep.fixed_horizon_fp_count,
        "fixed_horizon_fp_pct": rep.fixed_horizon_fp_pct,
        "naive_peeking_fp_count": rep.naive_peeking_fp_count,
        "naive_peeking_fp_pct": rep.naive_peeking_fp_pct,
        "obrien_fleming_fp_count": rep.obrien_fleming_fp_count,
        "obrien_fleming_fp_pct": rep.obrien_fleming_fp_pct,
        "inflation_multiplier": rep.inflation_multiplier,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
