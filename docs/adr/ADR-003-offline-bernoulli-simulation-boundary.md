# ADR-003: Offline Bernoulli Simulation Boundary and Production Telemetry Limits

## Status
Accepted

## Context
Deterministic Bernoulli A/A and A/B simulations prove the exact mathematics of peeking inflation, chi-square SRM detection power, and Type-M exaggeration without requiring production event warehouses. However, production experimentation platforms face additional complexity not captured by independent Bernoulli trials.

## Decision
Document the exact boundary between verified offline proofs and live production requirements:
1. **Verified offline:** Exact 1-df chi-square SRM p-values, O'Brien-Fleming Type I error control across 10 interim looks, attrition-driven false-win suppression, analytical two-proportion sample sizing, and Type-M exaggeration on underpowered tests.
2. **Requires live production telemetry:** Ratio metrics (revenue per session, clicks per query) requiring Delta-method or bootstrap variance, pre-experiment variance reduction (CUPED), weekday seasonality drift, and marketplace network interference violating SUTVA.

## Consequences
- Reviewers see immediately which statistical invariants hold universally (SRM-first gating, sequential alpha spending, Type-M exaggeration) and what must be added when extending to continuous revenue or clustered experiments.
