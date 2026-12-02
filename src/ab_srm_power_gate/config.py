"""Policy schema, JSON loading, and boundary validation for A/B experimentation gates.

Keeps simulation counts, arm sizes, baseline conversion rates, peeking counts,
and significance thresholds in config/default_policy.json.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


class PolicyError(ValueError):
    """Raised when an experimentation gate policy violates statistical bounds."""


@dataclass(frozen=True)
class ExperimentConfig:
    """Monte Carlo sizing, arm volume, baseline conversion rate, and interim peeks."""

    num_simulations: int = 500
    users_per_arm: int = 10000
    baseline_rate: float = 0.08
    num_peeks: int = 10
    expected_split: float = 0.50


@dataclass(frozen=True)
class GatesConfig:
    """Type I error, SRM threshold, target power, and MDE configuration."""

    alpha: float = 0.05
    srm_alpha: float = 0.001
    target_power: float = 0.80
    mde_relative: float = 0.05


@dataclass(frozen=True)
class GatePolicy:
    """Complete validated configuration for an A/B SRM and power audit."""

    seed: int = 42
    experiment: ExperimentConfig = ExperimentConfig()
    gates: GatesConfig = GatesConfig()

    def validate(self) -> None:
        """Verify all statistical parameters before executing any simulation."""
        if self.seed < 0:
            raise PolicyError("seed must be non-negative")
        e = self.experiment
        if e.num_simulations < 20 or e.num_simulations > 10000:
            raise PolicyError("num_simulations must be between 20 and 10000")
        if e.users_per_arm < 100:
            raise PolicyError("users_per_arm must be at least 100")
        if not (0.005 <= e.baseline_rate <= 0.95):
            raise PolicyError("baseline_rate must be in [0.005, 0.95]")
        if e.num_peeks < 1 or e.num_peeks > 50:
            raise PolicyError("num_peeks must be between 1 and 50")
        if not (0.10 <= e.expected_split <= 0.90):
            raise PolicyError("expected_split must be in [0.10, 0.90]")

        g = self.gates
        if not (0.001 <= g.alpha <= 0.25):
            raise PolicyError("alpha must be in [0.001, 0.25]")
        if not (1e-6 <= g.srm_alpha <= 0.10):
            raise PolicyError("srm_alpha must be in [1e-6, 0.10]")
        if not (0.50 <= g.target_power < 0.999):
            raise PolicyError("target_power must be in [0.50, 0.999)")
        if not (0.005 <= g.mde_relative <= 1.0):
            raise PolicyError("mde_relative must be in [0.005, 1.0]")

    def with_overrides(
        self,
        *,
        num_simulations: int | None = None,
        users_per_arm: int | None = None,
        num_peeks: int | None = None,
        alpha: float | None = None,
        srm_alpha: float | None = None,
    ) -> GatePolicy:
        """Return a validated copy with selected fields overridden."""
        new_exp = replace(
            self.experiment,
            num_simulations=(
                num_simulations
                if num_simulations is not None
                else self.experiment.num_simulations
            ),
            users_per_arm=(
                users_per_arm
                if users_per_arm is not None
                else self.experiment.users_per_arm
            ),
            num_peeks=num_peeks if num_peeks is not None else self.experiment.num_peeks,
        )
        new_gates = replace(
            self.gates,
            alpha=alpha if alpha is not None else self.gates.alpha,
            srm_alpha=srm_alpha if srm_alpha is not None else self.gates.srm_alpha,
        )
        updated = replace(self, experiment=new_exp, gates=new_gates)
        updated.validate()
        return updated


def _require_dict(raw: dict[str, Any], key: str) -> dict[str, Any]:
    val = raw.get(key, {})
    if not isinstance(val, dict):
        raise PolicyError(f"policy section '{key}' must be a JSON object")
    return val


def load_policy(path: str | Path) -> GatePolicy:
    """Load and validate a GatePolicy from a JSON file."""
    p = Path(path)
    if not p.is_file():
        raise PolicyError(f"policy file not found: {p}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PolicyError(f"invalid JSON in policy file: {exc}") from exc
    if not isinstance(raw, dict):
        raise PolicyError("policy root must be a JSON object")

    try:
        policy = GatePolicy(
            seed=int(raw.get("seed", 42)),
            experiment=ExperimentConfig(**_require_dict(raw, "experiment")),
            gates=GatesConfig(**_require_dict(raw, "gates")),
        )
    except TypeError as exc:
        raise PolicyError(f"unexpected field in policy JSON: {exc}") from exc

    policy.validate()
    return policy
