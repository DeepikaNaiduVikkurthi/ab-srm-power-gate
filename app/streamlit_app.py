"""Optional local Streamlit experimentation scorecard reading docs/experiments/*.json.

Run with: streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "docs" / "experiments"


def load_experiment_bundle(exp_dir: Path = EXP_DIR) -> dict[str, dict]:
    """Load all committed experiment JSON payloads."""
    bundle: dict[str, dict] = {}
    for path in sorted(exp_dir.glob("*.json")):
        bundle[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return bundle


def main() -> None:
    """Render local Streamlit dashboard when streamlit is installed."""
    import streamlit as st  # type: ignore[import-not-found]

    st.set_page_config(page_title="ab-srm-power-gate Scorecard", layout="wide")
    st.title("ab-srm-power-gate: SRM, Peeking & Power Scorecard")

    bundle = load_experiment_bundle()
    exp1 = bundle.get("exp1_peeking_inflation", {})
    if not exp1:
        st.warning("Run `make experiments` first to generate docs/experiments/*.json.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Fixed-Horizon FP Rate", f"{exp1['fixed_horizon_fp_pct']}%")
    c2.metric("Naive Daily Peeking FP", f"{exp1['naive_peeking_fp_pct']}%")
    c3.metric("O'Brien-Fleming FP", f"{exp1['obrien_fleming_fp_pct']}%")


if __name__ == "__main__":
    main()
