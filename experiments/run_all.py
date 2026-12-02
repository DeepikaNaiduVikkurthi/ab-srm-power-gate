"""Run all three deterministic A/B experimentation audits and print a summary."""

from __future__ import annotations

from experiments import (
    exp1_peeking_inflation,
    exp2_srm_attrition_power,
    exp3_power_and_type_m,
)


def main() -> int:
    e1 = exp1_peeking_inflation.run()
    e2 = exp2_srm_attrition_power.run()
    e3 = exp3_power_and_type_m.run()

    print("Completed 3 deterministic experiments:")
    print(
        f"  Exp 1 (Peeking): Fixed={e1['fixed_horizon_fp_pct']}% | "
        f"Naive={e1['naive_peeking_fp_pct']}% ({e1['inflation_multiplier']}x) | "
        f"OBF={e1['obrien_fleming_fp_pct']}%"
    )
    print(
        f"  Exp 2 (SRM):     0.5% skew power={e2['sweep'][1]['srm_detection_power_pct']}% -> "
        f"4.0% skew power={e2['sweep'][5]['srm_detection_power_pct']}%"
    )
    print(
        f"  Exp 3 (Type-M):  1k/arm Type-M={e3['sweep'][0]['type_m_exaggeration_ratio']}x "
        f"(power={e3['sweep'][0]['empirical_power_pct']}%) | "
        f"80% power requires {e3['analytical_required_per_arm_80pct']:,d}/arm"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
