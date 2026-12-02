<p align="center">
  <img src="docs/banner.svg" alt="ab-srm-power-gate: SRM, Sequential Peeking, and Type-M Power Guardrails" width="100%">
</p>

<p align="center">
  <a href="https://github.com/deepikanaiduv/ab-srm-power-gate/actions/workflows/ci.yml"><img src="https://github.com/deepikanaiduv/ab-srm-power-gate/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="https://deepikanaiduv.github.io/ab-srm-power-gate/"><img src="https://img.shields.io/badge/Interactive_Explorer-GitHub_Pages-38bdf8" alt="Interactive Explorer"></a>
  <img src="https://img.shields.io/badge/Python-3.11%20|%203.12%20|%203.13-3776ab" alt="Python Versions">
  <img src="https://img.shields.io/badge/Tests-70_passed-22c55e" alt="Tests">
  <img src="https://img.shields.io/badge/Line_Coverage-100.0%25-16a34a" alt="Line Coverage">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-64748b" alt="MIT License"></a>
</p>

<p align="center">
  <strong>Zero-dependency A/B experimentation guardrails for Sample-Ratio Mismatch (SRM), O'Brien-Fleming sequential peeking control, and Type-M power auditing: stops broken randomization and daily dashboard peeking from shipping zero-lift features.</strong>
</p>

## The structural impossibility

A two-proportion p-value on an A/B test assumes valid randomization and a single fixed-horizon evaluation. No matter how small the reported p-value is, it structurally **cannot** answer three production questions:

1. Did the experiment actually randomize users at the intended split, or did a broken assignment / telemetry-drop bug create a **Sample-Ratio Mismatch (SRM)** that manufactures a fake conversion lift?
2. How many times did the team peek at the dashboard before declaring `p < 0.05`, and how far did sequential peeking inflate the real false-positive rate?
3. When an underpowered test crosses `p < 0.05`, by what multiple (the **Type-M exaggeration ratio**) does the reported lift overstate the true treatment effect?

## The uncomfortable numbers

Across **500 null A/A experiments** (`10,000` users/arm, `10` daily peeks, `alpha=0.05`) and paired SRM / power sweeps:

- **Daily peeking destroys `alpha=0.05`:** Type I error jumps from **4.4% fixed-horizon** to **19.2% under daily peeking** (**4.36x Type I error inflation**). O'Brien-Fleming spending brings it back to **4.8% with O'Brien-Fleming**.
- **SRM chi-square has a severe small-skew blind spot (unflattering to the gate itself):** At `N = 20,000` and `srm_alpha = 0.001`, chi-square has only **0.33% SRM power at 0.5% skew** and **23.67% SRM power at 2.0% skew**! It only becomes decisive at larger skews: **71.0% SRM power at 3.0% skew** (cutting **20.67% naive false wins at 3.0% skew** down to **6.0% gated false wins at 3.0% skew**), **98.0% SRM power at 4.0% skew**, and **100.0% SRM power at 5.0% skew** (cutting **52.0% naive false wins at 5.0% skew** to **0.0% gated false wins at 5.0% skew**).
- **Underpowered wins are wildly exaggerated:** Detecting a true `+5%` relative lift on an `8%` baseline at 80% power requires **73,853 users per arm**. Running at `1,000/arm` yields only **6.5% power at 1,000/arm** with an **8.5x Type-M exaggeration at 1,000/arm**; even at `10,000/arm`, you get **16.75% power at 10,000/arm** and **2.62x Type-M exaggeration at 10,000/arm**.

Credibility receipt: **70 tests** passing at **100.0% line coverage**, zero mandatory runtime dependencies, and all 23 figures are re-verified directly against this document by `tools/check_numbers.py` in CI.

## Quickstart

Prerequisites: Python 3.11+ and `make` (no SciPy, no API keys, no network required).

```bash
git clone https://github.com/deepikanaiduv/ab-srm-power-gate.git
cd ab-srm-power-gate
python3 -m pip install --no-deps -e .

# Reproduce the peeking inflation and SRM attrition tables in one command
PYTHONPATH=src python3 -m ab_srm_power_gate.cli audit --compare

# Gate a single experiment on SRM before interpreting conversion lift (exits 2 on SRM failure)
PYTHONPATH=src python3 -m ab_srm_power_gate.cli check \
  --conv-control 800 --n-control 10000 --conv-treatment 820 --n-treatment 9200

# Run full offline verification: hygiene, AST lint, 70 tests + 100% coverage, and README receipts
make verify
```

## 1. Sequential peeking inflation vs. O'Brien-Fleming spending (Exp 1)

| Stopping Policy | False Positives (of 500) | Empirical Type I Error | Relative to Fixed Horizon |
| --- | ---: | ---: | ---: |
| `fixed_horizon_single_look` | 22 / 500 | 4.40% | 1.00x |
| `naive_daily_peeking` (10 looks) | 96 / 500 | 19.20% | 4.36x |
| `obrien_fleming_sequential` (10 looks) | 24 / 500 | 4.80% | 1.09x |

## 2. SRM detection power and attrition false-win suppression (Exp 2)

Simulating selective low-intent user attrition from Treatment (`N = 20,000`, `300` trials per skew level, `srm_alpha = 0.001`) proves both why SRM gating is mandatory and where its statistical resolution ends (see [ADR-001](docs/adr/ADR-001-srm-gate-before-metric-inference.md)):

| Split Skew | SRM Detection Power | Naive False Wins (`p < 0.05`) | Gated False Wins (SRM-First) |
| ---: | ---: | ---: | ---: |
| 0.0% | 0.00% | 2.67% | 2.67% |
| 0.5% | 0.33% | 1.33% | 1.33% |
| 1.0% | 2.67% | 3.67% | 3.67% |
| 2.0% | 23.67% | 10.67% | 7.33% |
| 3.0% | 71.00% | 20.67% | 6.00% |
| 4.0% | 98.00% | 31.67% | 1.00% |
| 5.0% | 100.00% | 52.00% | 0.00% |

## 3. Underpowered MDE and Type-M winner's-curse exaggeration (Exp 3)

For a true `+5.0%` relative lift (`8.0% -> 8.4%` conversion, `400` trials per arm size):

| Users per Arm | Empirical Power | Mean Significant Lift | Type-M Exaggeration Ratio |
| ---: | ---: | ---: | ---: |
| 1,000 | 6.50% | +42.49% | 8.50x |
| 2,500 | 8.00% | +24.86% | 4.97x |
| 5,000 | 10.50% | +16.94% | 3.39x |
| 10,000 | 16.75% | +13.10% | 2.62x |
| 25,000 | 37.50% | +8.05% | 1.61x |
| 75,000 | 80.25% | +5.49% | 1.10x |

Only at `75,000` users/arm (matching the analytical **73,853 users per arm** requirement) do you reach **80.25% power at 75,000/arm** with **1.1x Type-M at 75,000/arm**.

## Bug the measurement found during this build

The initial `obrien_fleming_boundary_p` draft used an approximate multiplier of `1.015` for `K >= 5`. Running the 500-simulation null A/A benchmark immediately revealed `31/500` false positives (`6.20%` Type I error, exceeding the `5.0%` nominal alpha). Replacing `1.015` with the exact published O'Brien-Fleming critical constant (`1.058` for `K >= 8`) brought empirical Type I error down to `24/500` (`4.80%`) (see [ADR-002](docs/adr/ADR-002-obrien-fleming-spending-over-naive-peeking.md)).

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="ab-srm-power-gate Architecture" width="100%">
</p>

```mermaid-source
flowchart LR
  IN[Arm Counts & Conversions] --> SRM[1-df Chi-Square SRM Gate<br/>srm_alpha=0.001]
  SRM -->|p < 0.001| BLK[BLOCKED_SRM / Exit 2]
  SRM -->|Pass| ZT[Two-Proportion Z-Test<br/>+ O'Brien-Fleming Boundary]
  ZT -->|p < bound & lift > 0| SHP[SHIP_WIN / Exit 0]
  ZT -->|Otherwise| NUL[NO_SHIP_NULL / Exit 0]
  SRM & ZT --> DB[SQLite View: v_scenario_gate_summary]
```

## Evidence and interactive explorer

- **Interactive GitHub Pages Explorer:** Open [`docs/index.html`](https://deepikanaiduv.github.io/ab-srm-power-gate/) for a zero-CDN browser explorer backed by the committed JSON receipts.
- **Optional Local Streamlit Scorecard:** Run `streamlit run app/streamlit_app.py` (when `[ui]` extra is installed).

<p align="center">
  <img src="docs/charts/srm_attrition_curve.png" alt="SRM Detection Power and Attrition False-Win Suppression" width="49%">
  <img src="docs/charts/power_type_m_curve.png" alt="Empirical Power vs Type-M Winner's Curse Exaggeration" width="49%">
</p>

<p align="center">
  <img src="docs/video/demo.gif" alt="Terminal replay of ab-srm-power-gate CLI and receipts check" width="90%">
</p>

*The GIF above is a deterministic replay of real captured stdout paced by measured execution ([MP4 version](docs/video/demo.mp4), [command manifest with exit codes](docs/video/manifest.json)).*

## What this cannot measure

Documented in full in [ADR-003](docs/adr/ADR-003-offline-bernoulli-simulation-boundary.md):

- **Verified offline:** Exact 1-df chi-square SRM p-values, O'Brien-Fleming Type I error control across 10 interim peeks, attrition-driven false-win suppression, analytical two-proportion sample sizing, and Type-M exaggeration on underpowered tests.
- **Requires live production telemetry:** Ratio metrics (revenue per session) needing Delta-method variance, CUPED pre-experiment covariate adjustment, weekday seasonality, and marketplace network interference.

## Layout, exit codes, and reproduction

```text
ab-srm-power-gate/
├── config/default_policy.json   # Simulation counts, arm sizes, alpha, srm_alpha, MDE
├── sql/                         # SQLite/BigQuery schema + v_scenario_gate_summary view
├── src/ab_srm_power_gate/       # Zero-dep exact stats engine, simulators, SQLite store, CLI
├── experiments/                 # 3 deterministic experiments writing docs/experiments/*.json
├── tests/                       # 70 property-named tests (100.0% line coverage)
├── tools/                       # AST linter, coverage runner, receipts, hygiene, evidence gen
├── app/streamlit_app.py         # Optional local Streamlit scorecard
└── docs/                        # Committed SVGs, charts, replay, 3 ADRs, metrics, Pages explorer
```

CLI exit codes (`python3 -m ab_srm_power_gate.cli check`):
- `0`: SRM passed (healthy randomization; reports `SHIP_WIN` or `NO_SHIP_NULL`).
- `2`: SRM failed (`BLOCKED_SRM`; metric inference suppressed).
- `3`: Invalid CLI arguments or policy validation failure.

Make targets: `make hygiene`, `make lint`, `make test`, `make experiments`, `make receipts`, `make evidence`, and `make verify`.

## Tech stack and Architecture Decision Records

| Component | Role in `ab-srm-power-gate` | Why chosen here |
| --- | --- | --- |
| Python 3.11+ `math` stdlib | Acklam PPF, `erfc` z-test & chi-square, O'Brien-Fleming | Exact deterministic statistics without SciPy wheel version drift |
| SQLite + SQL views | Experiment assignment logs and scenario gate summaries | Portable SQL (`sql/experiment_views.sql`) mirroring BigQuery/Redshift |
| `tools/run_tests.py` + `check_lint.py` | 70 property tests, 100.0% AST coverage, 100-char lint | Air-gapped JUnit XML and coverage JSON |
| Matplotlib + Pillow + ffmpeg | SRM & Type-M charts, social card, terminal replay | Regenerable evidence tied directly to `docs/metrics.json` |

ADRs:
- [ADR-001: Gate Every Experiment on Sample-Ratio Mismatch Before Metric Inference](docs/adr/ADR-001-srm-gate-before-metric-inference.md)
- [ADR-002: O'Brien-Fleming Alpha Spending Over Naive Daily Peeking](docs/adr/ADR-002-obrien-fleming-spending-over-naive-peeking.md)
- [ADR-003: Offline Bernoulli Simulation Boundary and Production Telemetry Limits](docs/adr/ADR-003-offline-bernoulli-simulation-boundary.md)

## The Pivot and future work

**Intentionally out of scope (The Pivot):** Always-valid mixture sequential probability ratio tests (mSPRT) for continuous streaming peeks are excluded from v1 because scheduled daily batch looks (`K=10`) with O'Brien-Fleming boundaries preserve higher final-look power for standard product experiments. Trigger condition to add mSPRT: when real-time automated guardrail alerting runs continuously per minute rather than on daily batch tables.

Next steps for v2:
- Add Delta-method variance and CUPED covariate adjustment for continuous revenue-per-user metrics.
- Add multi-arm Bonferroni/Holm family-wise correction for A/B/C/D experiments.
- First metric to watch in production: weekly `srm_block_pct` broken down by client platform (iOS, Android, Web) to catch SDK assignment regressions early.
