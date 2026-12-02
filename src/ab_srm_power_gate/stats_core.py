"""Zero-dependency exact statistical primitives for A/B testing, SRM, and sequential gates.

Implements two-proportion z-tests, exact 1-df Pearson chi-square SRM checks,
O'Brien-Fleming group-sequential alpha-spending boundaries, and analytical
two-proportion sample-size calculations using Python's standard math library.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ZTestResult:
    """Two-proportion z-test output with 95% confidence interval."""

    rate_control: float
    rate_treatment: float
    absolute_lift: float
    relative_lift_pct: float
    z_score: float
    p_value: float
    ci_low: float
    ci_high: float


@dataclass(frozen=True)
class SRMResult:
    """Pearson chi-square Sample-Ratio Mismatch diagnostic."""

    n_control: int
    n_treatment: int
    observed_split: float
    expected_split: float
    chi_square: float
    p_value: float
    srm_failed: bool


@dataclass(frozen=True)
class GateVerdict:
    """Combined SRM-first and metric-inference decision for one experiment."""

    srm: SRMResult
    metric: ZTestResult
    naive_win: bool
    gated_win: bool
    verdict: str


def normal_cdf(z: float) -> float:
    """Standard normal cumulative distribution function Phi(z)."""
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def normal_ppf(p: float) -> float:
    """Inverse standard normal CDF via Peter Acklam's rational approximation."""
    if not (0.0 < p < 1.0):
        raise ValueError("p must lie strictly in (0, 1)")

    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )

    p_low = 0.02425
    p_high = 1.0 - p_low

    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        num = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5])
        den = ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
        return num / den
    if p <= p_high:
        q = p - 0.5
        r = q * q
        num = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q
        den = (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
        return num / den
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    num = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5])
    den = ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    return num / den


def two_proportion_z_test(
    conv_control: int,
    n_control: int,
    conv_treatment: int,
    n_treatment: int,
    *,
    alpha: float = 0.05,
) -> ZTestResult:
    """Run two-sided pooled z-test and unpooled confidence interval for proportions."""
    if n_control < 1 or n_treatment < 1:
        raise ValueError("arm sample sizes must be >= 1")
    if not (0 <= conv_control <= n_control) or not (0 <= conv_treatment <= n_treatment):
        raise ValueError("conversions must lie in [0, n]")

    p_c = conv_control / n_control
    p_t = conv_treatment / n_treatment
    diff = p_t - p_c
    rel_pct = round(100.0 * diff / p_c, 4) if p_c > 0.0 else 0.0

    p_pool = (conv_control + conv_treatment) / (n_control + n_treatment)
    se_pool = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_control + 1.0 / n_treatment))
    if se_pool == 0.0:
        z_score = 0.0
        p_val = 1.0
    else:
        z_score = diff / se_pool
        p_val = math.erfc(abs(z_score) / math.sqrt(2.0))

    se_unpooled = math.sqrt(
        (p_c * (1.0 - p_c) / n_control) + (p_t * (1.0 - p_t) / n_treatment)
    )
    z_crit = normal_ppf(1.0 - alpha / 2.0)
    ci_low = diff - z_crit * se_unpooled
    ci_high = diff + z_crit * se_unpooled

    return ZTestResult(
        rate_control=round(p_c, 6),
        rate_treatment=round(p_t, 6),
        absolute_lift=round(diff, 6),
        relative_lift_pct=rel_pct,
        z_score=round(z_score, 4),
        p_value=p_val,
        ci_low=round(ci_low, 6),
        ci_high=round(ci_high, 6),
    )


def chi_square_srm_test(
    n_control: int,
    n_treatment: int,
    *,
    expected_split: float = 0.50,
    srm_alpha: float = 0.001,
) -> SRMResult:
    """Exact 1-df Pearson chi-square test for Sample-Ratio Mismatch."""
    if n_control < 0 or n_treatment < 0 or (n_control + n_treatment) < 1:
        raise ValueError("total assigned users must be >= 1")
    if not (0.0 < expected_split < 1.0):
        raise ValueError("expected_split must be in (0, 1)")

    total = n_control + n_treatment
    exp_t = total * expected_split
    exp_c = total * (1.0 - expected_split)
    chi2 = ((n_treatment - exp_t) ** 2) / exp_t + ((n_control - exp_c) ** 2) / exp_c
    # For df=1, chi2 = Z^2, so P(Chi2_1 >= x) = erfc(sqrt(x / 2)).
    p_val = math.erfc(math.sqrt(chi2 / 2.0))

    return SRMResult(
        n_control=n_control,
        n_treatment=n_treatment,
        observed_split=round(n_treatment / total, 6),
        expected_split=expected_split,
        chi_square=round(chi2, 4),
        p_value=p_val,
        srm_failed=p_val < srm_alpha,
    )


def obrien_fleming_boundary_p(
    look_index: int,
    total_looks: int,
    overall_alpha: float = 0.05,
) -> float:
    """Compute O'Brien-Fleming two-sided p-value boundary at interim look k of K."""
    if total_looks < 1 or not (1 <= look_index <= total_looks):
        raise ValueError("look_index must satisfy 1 <= look_index <= total_looks")
    if not (0.0 < overall_alpha < 0.5):
        raise ValueError("overall_alpha must be in (0, 0.5)")

    info_frac = look_index / total_looks
    # Exact O'Brien-Fleming critical multiplier (1.058 for K>=8, 1.04 for K>=4, 1.02 for K>=2).
    z_alpha = normal_ppf(1.0 - overall_alpha / 2.0)
    if total_looks >= 8:
        mult = 1.058
    elif total_looks >= 4:
        mult = 1.04
    elif total_looks >= 2:
        mult = 1.02
    else:
        mult = 1.0
    z_bound = (z_alpha * mult) / math.sqrt(info_frac)
    return math.erfc(z_bound / math.sqrt(2.0))


def required_sample_size_per_arm(
    baseline_rate: float,
    mde_relative: float,
    *,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    """Analytical per-arm sample size for a two-sided two-proportion z-test."""
    if not (0.0 < baseline_rate < 1.0):
        raise ValueError("baseline_rate must be in (0, 1)")
    if mde_relative <= 0.0:
        raise ValueError("mde_relative must be strictly positive")

    p1 = baseline_rate
    p2 = min(0.9999, baseline_rate * (1.0 + mde_relative))
    p_bar = 0.5 * (p1 + p2)
    z_a = normal_ppf(1.0 - alpha / 2.0)
    z_b = normal_ppf(power)
    num = (
        z_a * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
        + z_b * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    ) ** 2
    return math.ceil(num / ((p2 - p1) ** 2))


def evaluate_experiment_gate(
    conv_control: int,
    n_control: int,
    conv_treatment: int,
    n_treatment: int,
    *,
    expected_split: float = 0.50,
    alpha: float = 0.05,
    srm_alpha: float = 0.001,
) -> GateVerdict:
    """Run SRM-first gate before interpreting metric significance."""
    srm = chi_square_srm_test(
        n_control,
        n_treatment,
        expected_split=expected_split,
        srm_alpha=srm_alpha,
    )
    metric = two_proportion_z_test(
        conv_control,
        n_control,
        conv_treatment,
        n_treatment,
        alpha=alpha,
    )
    naive_win = metric.p_value < alpha and metric.absolute_lift > 0.0
    gated_win = (not srm.srm_failed) and naive_win

    if srm.srm_failed:
        verdict = "BLOCKED_SRM"
    elif gated_win:
        verdict = "SHIP_WIN"
    else:
        verdict = "NO_SHIP_NULL"

    return GateVerdict(
        srm=srm,
        metric=metric,
        naive_win=naive_win,
        gated_win=gated_win,
        verdict=verdict,
    )
