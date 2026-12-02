"""Experiment 3: Empirical power and Type-M winner's-curse exaggeration across arm sizes."""

from __future__ import annotations

import json
from pathlib import Path

from ab_srm_power_gate.config import load_policy
from ab_srm_power_gate.simulator import simulate_power_and_type_m

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "docs" / "experiments" / "exp3_power_and_type_m.json"


def run() -> dict:
    policy = load_policy(ROOT / "config" / "default_policy.json")
    data = simulate_power_and_type_m(
        policy,
        arm_sizes=(1000, 2500, 5000, 10000, 25000, 75000),
        trials_per_size=400,
    )
    payload = {
        "experiment": "exp3_power_and_type_m",
        "seed": policy.seed,
        **data,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
