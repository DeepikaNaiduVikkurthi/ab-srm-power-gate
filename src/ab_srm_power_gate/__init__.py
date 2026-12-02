"""A/B experimentation guardrails for SRM, O'Brien-Fleming peeking, and Type-M power."""

from ab_srm_power_gate.config import GatePolicy, PolicyError, load_policy
from ab_srm_power_gate.simulator import (
    PeekingAuditReport,
    simulate_peeking_inflation,
    simulate_power_and_type_m,
    simulate_srm_and_attrition,
)
from ab_srm_power_gate.stats_core import (
    GateVerdict,
    SRMResult,
    ZTestResult,
    chi_square_srm_test,
    evaluate_experiment_gate,
    obrien_fleming_boundary_p,
    required_sample_size_per_arm,
    two_proportion_z_test,
)

__version__ = "1.0.0"

__all__ = [
    "GatePolicy",
    "GateVerdict",
    "PeekingAuditReport",
    "PolicyError",
    "SRMResult",
    "ZTestResult",
    "__version__",
    "chi_square_srm_test",
    "evaluate_experiment_gate",
    "load_policy",
    "obrien_fleming_boundary_p",
    "required_sample_size_per_arm",
    "simulate_peeking_inflation",
    "simulate_power_and_type_m",
    "simulate_srm_and_attrition",
    "two_proportion_z_test",
]
