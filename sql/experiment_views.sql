-- Analytical SQL views for SRM failure rates and false-win suppression across scenarios.

CREATE VIEW IF NOT EXISTS v_scenario_gate_summary AS
SELECT
    run_id,
    scenario,
    COUNT(*) AS total_experiments,
    SUM(srm_failed) AS srm_blocked,
    ROUND(100.0 * SUM(srm_failed) / COUNT(*), 2) AS srm_block_pct,
    SUM(naive_win) AS naive_wins,
    ROUND(100.0 * SUM(naive_win) / COUNT(*), 2) AS naive_win_pct,
    SUM(gated_win) AS gated_wins,
    ROUND(100.0 * SUM(gated_win) / COUNT(*), 2) AS gated_win_pct
FROM ab_experiment_results
GROUP BY run_id, scenario;
