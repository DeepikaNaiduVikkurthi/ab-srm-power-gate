"""Collect verified test, coverage, and experiment metrics into docs/metrics.json."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "docs" / "experiments"
OUT_PATH = ROOT / "docs" / "metrics.json"


def _load_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"required report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _run_cmd(cmd: list[str]) -> None:
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect verified A/B gate metrics.")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--skip-experiments", action="store_true")
    args = parser.parse_args(argv)

    if not args.skip_tests:
        _run_cmd(
            [
                sys.executable,
                "tools/run_tests.py",
                "--junit",
                "reports/junit.xml",
                "--coverage-json",
                "reports/coverage.json",
            ]
        )

    if not args.skip_experiments:
        _run_cmd([sys.executable, "experiments/run_all.py"])

    cov = _load_json(ROOT / "reports" / "coverage.json")
    exp1 = _load_json(EXP_DIR / "exp1_peeking_inflation.json")
    exp2 = _load_json(EXP_DIR / "exp2_srm_attrition_power.json")
    exp3 = _load_json(EXP_DIR / "exp3_power_and_type_m.json")

    srm = {row["skew_pct"]: row for row in exp2["sweep"]}
    pwr = {row["users_per_arm"]: row for row in exp3["sweep"]}

    metrics = {
        "tests_total": cov["tests_total"],
        "coverage_line_pct": cov["coverage_line_pct"],
        "num_simulations": exp1["num_simulations"],
        "fixed_fp_pct": exp1["fixed_horizon_fp_pct"],
        "naive_peeking_fp_pct": exp1["naive_peeking_fp_pct"],
        "obf_fp_pct": exp1["obrien_fleming_fp_pct"],
        "peeking_inflation_mult": exp1["inflation_multiplier"],
        "srm_power_05_pct": srm[0.5]["srm_detection_power_pct"],
        "srm_power_20_pct": srm[2.0]["srm_detection_power_pct"],
        "srm_power_30_pct": srm[3.0]["srm_detection_power_pct"],
        "srm_power_40_pct": srm[4.0]["srm_detection_power_pct"],
        "srm_power_50_pct": srm[5.0]["srm_detection_power_pct"],
        "naive_false_win_50_pct": srm[5.0]["naive_false_win_pct"],
        "gated_false_win_50_pct": srm[5.0]["gated_false_win_pct"],
        "naive_false_win_30_pct": srm[3.0]["naive_false_win_pct"],
        "gated_false_win_30_pct": srm[3.0]["gated_false_win_pct"],
        "required_per_arm_80pct": exp3["analytical_required_per_arm_80pct"],
        "power_1k_pct": pwr[1000]["empirical_power_pct"],
        "type_m_1k": pwr[1000]["type_m_exaggeration_ratio"],
        "power_10k_pct": pwr[10000]["empirical_power_pct"],
        "type_m_10k": pwr[10000]["type_m_exaggeration_ratio"],
        "power_75k_pct": pwr[75000]["empirical_power_pct"],
        "type_m_75k": pwr[75000]["type_m_exaggeration_ratio"],
    }

    anchors = {
        "tests_total": ["{} tests"],
        "coverage_line_pct": ["{}% line coverage"],
        "num_simulations": ["{} null A/A experiments"],
        "fixed_fp_pct": ["{}% fixed-horizon"],
        "naive_peeking_fp_pct": ["{}% under daily peeking"],
        "obf_fp_pct": ["{}% with O'Brien-Fleming"],
        "peeking_inflation_mult": ["{}x Type I error inflation"],
        "srm_power_05_pct": ["{}% SRM power at 0.5% skew"],
        "srm_power_20_pct": ["{}% SRM power at 2.0% skew"],
        "srm_power_30_pct": ["{}% SRM power at 3.0% skew"],
        "srm_power_40_pct": ["{}% SRM power at 4.0% skew"],
        "srm_power_50_pct": ["{}% SRM power at 5.0% skew"],
        "naive_false_win_50_pct": ["{}% naive false wins at 5.0% skew"],
        "gated_false_win_50_pct": ["{}% gated false wins at 5.0% skew"],
        "naive_false_win_30_pct": ["{}% naive false wins at 3.0% skew"],
        "gated_false_win_30_pct": ["{}% gated false wins at 3.0% skew"],
        "required_per_arm_80pct": ["{} users per arm"],
        "power_1k_pct": ["{}% power at 1,000/arm"],
        "type_m_1k": ["{}x Type-M exaggeration at 1,000/arm"],
        "power_10k_pct": ["{}% power at 10,000/arm"],
        "type_m_10k": ["{}x Type-M exaggeration at 10,000/arm"],
        "power_75k_pct": ["{}% power at 75,000/arm"],
        "type_m_75k": ["{}x Type-M at 75,000/arm"],
    }

    payload = {
        "metrics": metrics,
        "anchors": anchors,
        "checked_documents": [
            "README.md",
            "CHANGELOG.md",
            "docs/adr/ADR-001-srm-gate-before-metric-inference.md",
            "docs/adr/ADR-002-obrien-fleming-spending-over-naive-peeking.md",
            "docs/adr/ADR-003-offline-bernoulli-simulation-boundary.md",
        ],
        "note": "Every value is produced by running the test suite and deterministic experiments.",
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(metrics)} verified metrics to {OUT_PATH.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
