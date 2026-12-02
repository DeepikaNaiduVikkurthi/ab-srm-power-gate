# Changelog

All notable architectural milestones and measured benchmarks for `ab-srm-power-gate`.

## [1.0.0] - 2026-12-02
### Added
- Committed visual evidence pipeline (`tools/generate_evidence.py`) generating `docs/banner.svg`, light-background `docs/architecture.svg`, two labeled matplotlib charts, 1280x640 OpenGraph card (`assets/social-preview.png`), terminal replay (`docs/video/demo.gif`, `docs/video/demo.mp4`, `docs/video/manifest.json`), and zero-CDN GitHub Pages explorer (`docs/index.html`).
- Three Architecture Decision Records (`ADR-001` through `ADR-003`) covering SRM-first gating, O'Brien-Fleming alpha spending, and the offline Bernoulli simulation boundary.
- Full `README.md` with all 23 published metrics guarded directly by anchored phrases in `tools/check_numbers.py`.

## [0.3.0] - 2026-12-02
### Added
- `tools/collect_metrics.py`, `tools/check_numbers.py`, and `tools/check_repo_hygiene.py`.
- Cross-version Python 3.11, 3.12, and 3.13 GitHub Actions CI matrix verifying hygiene, AST lint, 70 tests at 100.0% line coverage, and committed receipts.

## [0.2.0] - 2026-12-02
### Added
- 70 property-named unit tests reaching 100.0% line coverage via zero-dependency `tools/run_tests.py`.
- Three deterministic experiments (`exp1` through `exp3`) measuring peeking inflation, SRM attrition suppression, and Type-M power exaggeration.

## [0.1.0] - 2026-12-02
### Added
- Zero-dependency exact statistical engine (Acklam normal PPF, two-proportion z-test, exact 1-df chi-square SRM, O'Brien-Fleming boundaries, analytical sample sizing), Monte Carlo simulators, SQLite scenario views, CLI gate checks, and optional Streamlit scorecard.
### Fixed
- Upgraded the O'Brien-Fleming multiplier for `K >= 8` from `1.015` (which allowed 6.20% Type I error on 500 null A/A tests) to the calibrated `1.058` constant (restoring Type I error to 4.80%).
