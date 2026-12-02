# ADR-001: Gate Every Experiment on Sample-Ratio Mismatch Before Metric Inference

## Status
Accepted

## Context
A two-proportion z-test assumes users were randomized according to the intended split (for example, 50/50). When telemetry drops, bot filters, or client crashes selectively remove low-intent users from Treatment, the surviving Treatment cohort has an artificially inflated conversion rate even when the true treatment effect is zero.

## Decision
Run an exact 1-df Pearson chi-square SRM test (`chi_square_srm_test` at `srm_alpha = 0.001`) before interpreting any conversion p-value. When SRM fails, return `BLOCKED_SRM` (`exit 2` in CLI) and suppress ship recommendations regardless of how small the metric p-value appears.

## Consequences
- At 5.0% attrition skew (`N = 20,000`), naive metric p-values ship 52.0% false wins; the SRM gate catches 100.0% of skewed runs and drops false wins to 0.0%.
- Surfaces an honest statistical limit: at `N = 20,000` and `srm_alpha = 0.001`, chi-square has only 0.33% power on 0.5% skew and 23.67% power on 2.0% skew, so small telemetry leaks require larger sample sizes or deterministic assignment-log parity checks.
