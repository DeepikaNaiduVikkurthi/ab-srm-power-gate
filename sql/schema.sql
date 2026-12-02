-- Schema for persisting A/B experiment SRM gates, peeking audits, and power checks.

CREATE TABLE IF NOT EXISTS ab_audit_runs (
    run_id TEXT PRIMARY KEY,
    created_utc TEXT NOT NULL,
    seed INTEGER NOT NULL,
    num_simulations INTEGER NOT NULL,
    users_per_arm INTEGER NOT NULL,
    baseline_rate REAL NOT NULL,
    num_peeks INTEGER NOT NULL,
    alpha REAL NOT NULL,
    srm_alpha REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS ab_experiment_results (
    run_id TEXT NOT NULL,
    experiment_id TEXT NOT NULL,
    scenario TEXT NOT NULL,
    n_control INTEGER NOT NULL,
    n_treatment INTEGER NOT NULL,
    conv_control INTEGER NOT NULL,
    conv_treatment INTEGER NOT NULL,
    srm_p_value REAL NOT NULL,
    srm_failed INTEGER NOT NULL,
    metric_p_value REAL NOT NULL,
    naive_win INTEGER NOT NULL,
    gated_win INTEGER NOT NULL,
    relative_lift_pct REAL NOT NULL,
    PRIMARY KEY (run_id, experiment_id),
    FOREIGN KEY (run_id) REFERENCES ab_audit_runs(run_id)
);

CREATE INDEX IF NOT EXISTS idx_ab_res_scenario
    ON ab_experiment_results (run_id, scenario);
