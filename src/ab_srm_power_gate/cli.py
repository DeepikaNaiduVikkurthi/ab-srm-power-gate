"""Command-line interface for A/B SRM, sequential peeking, and power gate audits.

Exit codes:
  0  Audit completed and single-experiment gate passed (or comparison printed).
  2  Single-experiment SRM check failed or peeking inflation exceeded alpha gate.
  3  Invalid CLI arguments or policy validation error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ab_srm_power_gate.config import GatePolicy, PolicyError, load_policy
from ab_srm_power_gate.simulator import (
    PeekingAuditReport,
    simulate_peeking_inflation,
    simulate_srm_and_attrition,
)
from ab_srm_power_gate.stats_core import evaluate_experiment_gate
from ab_srm_power_gate.storage import persist_srm_records

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[2] / "config" / "default_policy.json"


def _format_audit(peeking: PeekingAuditReport, srm_rows: list[dict]) -> str:
    lines = [
        "A/B Experimentation SRM & Sequential Peeking Guard Audit",
        (
            f"Null A/A Suite: {peeking.num_simulations} simulations | "
            f"{peeking.users_per_arm:,d} users/arm | {peeking.num_peeks} interim peeks | "
            f"alpha={peeking.alpha}"
        ),
        "",
        f"{'Stopping Policy':<30} {'False Positives':>16} {'Type I Error':>14}",
        f"{'-' * 30} {'-' * 16} {'-' * 14}",
        (
            f"{'fixed_horizon_single_look':<30} "
            f"{peeking.fixed_horizon_fp_count:>10d}/{peeking.num_simulations:<5d} "
            f"{peeking.fixed_horizon_fp_pct:>13.2f}%"
        ),
        (
            f"{'naive_daily_peeking':<30} "
            f"{peeking.naive_peeking_fp_count:>10d}/{peeking.num_simulations:<5d} "
            f"{peeking.naive_peeking_fp_pct:>13.2f}%"
        ),
        (
            f"{'obrien_fleming_sequential':<30} "
            f"{peeking.obrien_fleming_fp_count:>10d}/{peeking.num_simulations:<5d} "
            f"{peeking.obrien_fleming_fp_pct:>13.2f}%"
        ),
        "",
        "SRM Detection Power & Attrition False-Win Suppression (N=20,000)",
        (
            f"{'Split Skew':>10} {'SRM Power':>12} {'Naive False Win':>17} "
            f"{'Gated False Win':>17}"
        ),
        f"{'-' * 10} {'-' * 12} {'-' * 17} {'-' * 17}",
    ]
    for row in srm_rows:
        lines.append(
            f"{row['skew_pct']:>9.2f}% {row['srm_detection_power_pct']:>11.2f}% "
            f"{row['naive_false_win_pct']:>16.2f}% {row['gated_false_win_pct']:>16.2f}%"
        )
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ab-srm-power-gate",
        description="SRM, sequential peeking, and Type-M power guardrails for A/B tests.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    audit_p = sub.add_parser("audit", help="Run Monte Carlo peeking and SRM attrition audit.")
    audit_p.add_argument("--policy", default=str(DEFAULT_POLICY_PATH))
    audit_p.add_argument("--simulations", type=int, default=None)
    audit_p.add_argument("--peeks", type=int, default=None)
    audit_p.add_argument("--compare", action="store_true")
    audit_p.add_argument("--json", action="store_true", dest="as_json")
    audit_p.add_argument("--sqlite-out", type=str, default=None)

    check_p = sub.add_parser("check", help="Gate a single A/B experiment on SRM before p-value.")
    check_p.add_argument("--conv-control", type=int, required=True)
    check_p.add_argument("--n-control", type=int, required=True)
    check_p.add_argument("--conv-treatment", type=int, required=True)
    check_p.add_argument("--n-treatment", type=int, required=True)
    check_p.add_argument("--expected-split", type=float, default=0.50)
    check_p.add_argument("--alpha", type=float, default=0.05)
    check_p.add_argument("--srm-alpha", type=float, default=0.001)
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning explicit exit codes."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "check":
        try:
            verdict = evaluate_experiment_gate(
                args.conv_control,
                args.n_control,
                args.conv_treatment,
                args.n_treatment,
                expected_split=args.expected_split,
                alpha=args.alpha,
                srm_alpha=args.srm_alpha,
            )
        except ValueError as exc:
            print(f"Input error: {exc}", file=sys.stderr)
            return 3
        print(
            f"Verdict: {verdict.verdict} | SRM p={verdict.srm.p_value:.6g} "
            f"(chi2={verdict.srm.chi_square}) | Metric p={verdict.metric.p_value:.6g} "
            f"(lift={verdict.metric.relative_lift_pct:+.2f}%)"
        )
        return 2 if verdict.srm.srm_failed else 0

    try:
        policy: GatePolicy = load_policy(args.policy)
        policy = policy.with_overrides(
            num_simulations=args.simulations,
            num_peeks=args.peeks,
        )
    except PolicyError as exc:
        print(f"Policy error: {exc}", file=sys.stderr)
        return 3

    peeking = simulate_peeking_inflation(policy)
    srm_rows, sample_recs = simulate_srm_and_attrition(policy, trials_per_skew=200)
    if args.sqlite_out:
        persist_srm_records(policy, sample_recs, args.sqlite_out, run_id="cli-audit")

    if args.as_json:
        payload = {
            "peeking": {
                "num_simulations": peeking.num_simulations,
                "fixed_horizon_fp_pct": peeking.fixed_horizon_fp_pct,
                "naive_peeking_fp_pct": peeking.naive_peeking_fp_pct,
                "obrien_fleming_fp_pct": peeking.obrien_fleming_fp_pct,
                "inflation_multiplier": peeking.inflation_multiplier,
            },
            "srm_sweep": srm_rows,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(_format_audit(peeking, srm_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
