# ADR-002: O'Brien-Fleming Alpha Spending Over Naive Daily Peeking

## Status
Accepted

## Context
Product dashboards refresh daily, tempting teams to stop an experiment the moment `p < 0.05`. Across 10 interim looks on a zero-lift A/A test, naive daily peeking inflates Type I error from 4.4% to 19.2% (a 4.36x inflation).

## Decision
Apply O'Brien-Fleming group-sequential boundaries (`obrien_fleming_boundary_p`) with critical multipliers calibrated to `total_looks` (`1.058` for `K >= 8`, `1.04` for `K >= 4`, `1.02` for `K >= 2`). Early looks require extreme evidence (`p < 1e-6` at look 1 of 10), preserving nearly the full `0.05` alpha budget for the final look.

## Consequences
- Restores empirical Type I error on 500 null A/A experiments from 19.2% down to 4.8% (within the 5.0% alpha budget).
- Prices the early-stopping trade-off honestly: small-to-moderate lifts cannot stop early on day 1 or day 2 under O'Brien-Fleming boundaries.
