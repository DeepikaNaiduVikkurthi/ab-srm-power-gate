"""SQLite persistence layer applying sql/schema.sql and sql/experiment_views.sql."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ab_srm_power_gate.config import GatePolicy

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_SCHEMA = _REPO_ROOT / "sql" / "schema.sql"
_DEFAULT_VIEWS = _REPO_ROOT / "sql" / "experiment_views.sql"


def persist_srm_records(
    policy: GatePolicy,
    records: list[dict[str, Any]],
    db_path: str | Path,
    run_id: str = "run-default",
    *,
    schema_path: Path = _DEFAULT_SCHEMA,
    views_path: Path = _DEFAULT_VIEWS,
) -> Path:
    """Persist sampled SRM experiment records into SQLite and create summary views."""
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(target))
    try:
        conn.executescript(schema_path.read_text(encoding="utf-8"))
        conn.executescript(views_path.read_text(encoding="utf-8"))

        created_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.execute("DELETE FROM ab_experiment_results WHERE run_id = ?", (run_id,))
        conn.execute("DELETE FROM ab_audit_runs WHERE run_id = ?", (run_id,))
        conn.execute(
            """
            INSERT INTO ab_audit_runs (
                run_id, created_utc, seed, num_simulations, users_per_arm,
                baseline_rate, num_peeks, alpha, srm_alpha
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                created_utc,
                policy.seed,
                policy.experiment.num_simulations,
                policy.experiment.users_per_arm,
                policy.experiment.baseline_rate,
                policy.experiment.num_peeks,
                policy.gates.alpha,
                policy.gates.srm_alpha,
            ),
        )
        conn.executemany(
            """
            INSERT INTO ab_experiment_results (
                run_id, experiment_id, scenario, n_control, n_treatment,
                conv_control, conv_treatment, srm_p_value, srm_failed,
                metric_p_value, naive_win, gated_win, relative_lift_pct
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    r["experiment_id"],
                    r["scenario"],
                    r["n_control"],
                    r["n_treatment"],
                    r["conv_control"],
                    r["conv_treatment"],
                    r["srm_p_value"],
                    int(r["srm_failed"]),
                    r["metric_p_value"],
                    int(r["naive_win"]),
                    int(r["gated_win"]),
                    r["relative_lift_pct"],
                )
                for r in records
            ],
        )
        conn.commit()
    finally:
        conn.close()
    return target


def query_scenario_summary(db_path: str | Path, run_id: str) -> list[dict[str, Any]]:
    """Read scenario gate summaries from SQL view v_scenario_gate_summary."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT scenario, total_experiments, srm_blocked, srm_block_pct,
                   naive_wins, naive_win_pct, gated_wins, gated_win_pct
            FROM v_scenario_gate_summary
            WHERE run_id = ?
            ORDER BY scenario ASC
            """,
            (run_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
