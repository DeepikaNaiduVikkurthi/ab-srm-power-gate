"""Deterministic Monte Carlo simulators for peeking inflation, SRM attrition, and Type-M power.

Uses seeded random.Random with normal-binomial approximation for large batches
(n >= 100) so all 500-run Monte Carlo audits execute in under a second with
bit-identical outputs across Python 3.11, 3.12, and 3.13.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from ab_srm_power_gate.config import GatePolicy
from ab_srm_power_gate.stats_core import (
    evaluate_experiment_gate,
    obrien_fleming_boundary_p,
    required_sample_size_per_arm,
    two_proportion_z_test,
)


def sample_binomial(rng: random.Random, n: int, p: float) -> int:
    """Deterministic Binomial(n, p) sampler using exact Bernoulli or continuity-corrected normal."""
    if n <= 0 or p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    if n <= 40 or n * p < 10.0 or n * (1.0 - p) < 10.0:
        return sum(1 for _ in range(n) if rng.random() < p)
    mean = n * p
    std = math.sqrt(n * p * (1.0 - p))
    draw = int(round(rng.gauss(mean, std)))
    return max(0, min(n, draw))


@dataclass(frozen=True)
class PeekingAuditReport:
    """False-positive rate comparison across fixed-horizon, naive peeking, and O'Brien-Fleming."""

    num_simulations: int
    users_per_arm: int
    num_peeks: int
    alpha: float
    fixed_horizon_fp_count: int
    fixed_horizon_fp_pct: float
    naive_peeking_fp_count: int
    naive_peeking_fp_pct: float
    obrien_fleming_fp_count: int
    obrien_fleming_fp_pct: float
    inflation_multiplier: float


def simulate_peeking_inflation(policy: GatePolicy) -> PeekingAuditReport:
    """Simulate A/A null experiments across fixed-horizon, daily peeking, and O'Brien-Fleming."""
    policy.validate()
    rng = random.Random(policy.seed)
    e = policy.experiment
    alpha = policy.gates.alpha

    batch_size = max(1, e.users_per_arm // e.num_peeks)
    obf_bounds = [
        obrien_fleming_boundary_p(k, e.num_peeks, alpha) for k in range(1, e.num_peeks + 1)
    ]

    fixed_fp = 0
    naive_fp = 0
    obf_fp = 0

    for _ in range(e.num_simulations):
        c_conv = 0
        t_conv = 0
        c_n = 0
        t_n = 0
        naive_hit = False
        obf_hit = False

        for look_idx in range(e.num_peeks):
            c_conv += sample_binomial(rng, batch_size, e.baseline_rate)
            t_conv += sample_binomial(rng, batch_size, e.baseline_rate)
            c_n += batch_size
            t_n += batch_size

            res = two_proportion_z_test(c_conv, c_n, t_conv, t_n, alpha=alpha)
            if res.p_value < alpha:
                naive_hit = True
            if res.p_value < obf_bounds[look_idx]:
                obf_hit = True

        final_res = two_proportion_z_test(c_conv, c_n, t_conv, t_n, alpha=alpha)
        if final_res.p_value < alpha:
            fixed_fp += 1
        if naive_hit:
            naive_fp += 1
        if obf_hit:
            obf_fp += 1

    n_sim = e.num_simulations
    fixed_pct = round(100.0 * fixed_fp / n_sim, 2)
    naive_pct = round(100.0 * naive_fp / n_sim, 2)
    obf_pct = round(100.0 * obf_fp / n_sim, 2)
    mult = round(naive_pct / fixed_pct, 2) if fixed_pct > 0.0 else 0.0

    return PeekingAuditReport(
        num_simulations=n_sim,
        users_per_arm=batch_size * e.num_peeks,
        num_peeks=e.num_peeks,
        alpha=alpha,
        fixed_horizon_fp_count=fixed_fp,
        fixed_horizon_fp_pct=fixed_pct,
        naive_peeking_fp_count=naive_fp,
        naive_peeking_fp_pct=naive_pct,
        obrien_fleming_fp_count=obf_fp,
        obrien_fleming_fp_pct=obf_pct,
        inflation_multiplier=mult,
    )


def simulate_srm_and_attrition(
    policy: GatePolicy,
    skew_pcts: tuple[float, ...] = (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0),
    trials_per_skew: int = 300,
) -> tuple[list[dict], list[dict]]:
    """Measure SRM detection power and attrition-induced false-win suppression across skews."""
    policy.validate()
    rng = random.Random(policy.seed + 101)
    total_n = policy.experiment.users_per_arm * 2
    base_p = policy.experiment.baseline_rate
    alpha = policy.gates.alpha
    srm_alpha = policy.gates.srm_alpha

    summary_rows: list[dict] = []
    sample_records: list[dict] = []

    for skew in skew_pcts:
        # Low-intent non-converting users drop out of treatment, shrinking treatment N
        # by 2*skew% while leaving converting users intact (true effect = 0, fake lift > 0).
        srm_blocked = 0
        naive_wins = 0
        gated_wins = 0

        drop_frac = min(0.25, (2.0 * skew) / 100.0)
        for trial in range(trials_per_skew):
            n_t_raw = sample_binomial(rng, total_n, policy.experiment.expected_split)
            n_c = total_n - n_t_raw
            conv_c = sample_binomial(rng, n_c, base_p)
            conv_t = sample_binomial(rng, n_t_raw, base_p)

            non_conv_t = n_t_raw - conv_t
            dropped = int(round(non_conv_t * drop_frac))
            n_t_obs = max(conv_t + 1, n_t_raw - dropped)

            verdict = evaluate_experiment_gate(
                conv_c,
                n_c,
                conv_t,
                n_t_obs,
                expected_split=policy.experiment.expected_split,
                alpha=alpha,
                srm_alpha=srm_alpha,
            )
            if verdict.srm.srm_failed:
                srm_blocked += 1
            if verdict.naive_win:
                naive_wins += 1
            if verdict.gated_win:
                gated_wins += 1

            if trial < 10:
                sample_records.append(
                    {
                        "experiment_id": f"SRM-{skew:.2f}-{trial:02d}",
                        "scenario": f"skew_{skew:.2f}pct",
                        "n_control": n_c,
                        "n_treatment": n_t_obs,
                        "conv_control": conv_c,
                        "conv_treatment": conv_t,
                        "srm_p_value": verdict.srm.p_value,
                        "srm_failed": verdict.srm.srm_failed,
                        "metric_p_value": verdict.metric.p_value,
                        "naive_win": verdict.naive_win,
                        "gated_win": verdict.gated_win,
                        "relative_lift_pct": verdict.metric.relative_lift_pct,
                    }
                )

        summary_rows.append(
            {
                "skew_pct": skew,
                "trials": trials_per_skew,
                "srm_detection_power_pct": round(100.0 * srm_blocked / trials_per_skew, 2),
                "naive_false_win_pct": round(100.0 * naive_wins / trials_per_skew, 2),
                "gated_false_win_pct": round(100.0 * gated_wins / trials_per_skew, 2),
            }
        )

    return summary_rows, sample_records


def simulate_power_and_type_m(
    policy: GatePolicy,
    arm_sizes: tuple[int, ...] = (1000, 2500, 5000, 10000, 20000, 40000),
    trials_per_size: int = 400,
) -> dict:
    """Measure statistical power and Type-M winner's-curse exaggeration across arm sizes."""
    policy.validate()
    rng = random.Random(policy.seed + 202)
    base_p = policy.experiment.baseline_rate
    mde = policy.gates.mde_relative
    true_lift_pct = round(mde * 100.0, 2)
    treat_p = base_p * (1.0 + mde)
    alpha = policy.gates.alpha

    analytical_n = required_sample_size_per_arm(
        base_p, mde, alpha=alpha, power=policy.gates.target_power
    )

    rows: list[dict] = []
    for n_arm in arm_sizes:
        sig_count = 0
        obs_lifts: list[float] = []
        for _ in range(trials_per_size):
            cc = sample_binomial(rng, n_arm, base_p)
            ct = sample_binomial(rng, n_arm, treat_p)
            res = two_proportion_z_test(cc, n_arm, ct, n_arm, alpha=alpha)
            if res.p_value < alpha and res.absolute_lift > 0.0:
                sig_count += 1
                obs_lifts.append(res.relative_lift_pct)

        power_pct = round(100.0 * sig_count / trials_per_size, 2)
        mean_sig_lift = round(sum(obs_lifts) / len(obs_lifts), 2) if obs_lifts else 0.0
        type_m = round(mean_sig_lift / true_lift_pct, 2) if obs_lifts else 0.0
        rows.append(
            {
                "users_per_arm": n_arm,
                "empirical_power_pct": power_pct,
                "mean_significant_lift_pct": mean_sig_lift,
                "type_m_exaggeration_ratio": type_m,
            }
        )

    return {
        "baseline_rate": base_p,
        "true_relative_lift_pct": true_lift_pct,
        "analytical_required_per_arm_80pct": analytical_n,
        "sweep": rows,
    }
