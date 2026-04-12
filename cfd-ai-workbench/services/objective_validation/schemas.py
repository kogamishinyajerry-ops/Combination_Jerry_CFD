"""Schemas for objective validation — task-specific engineering objective QA."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ObjectiveValidationStatus(str, Enum):
    """Verdict for a single objective check or overall objective validation."""
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class ComparisonOperator(str, Enum):
    """How to compare actual value against target."""
    LE = "le"   # actual <= target (e.g., Cd <= 0.02)
    GE = "ge"   # actual >= target (e.g., Cl >= 0.5)
    EQ = "eq"   # actual == target
    ABS_LT = "abs_lt"  # |actual - target| < tolerance (convergence to target)
    IN_RANGE = "in_range"  # target_min <= actual <= target_max


class ObjectiveSpec(BaseModel):
    """
    A single engineering objective specification.

    Describes a task-specific goal extracted from the study specification,
    physics plan, or acceptance contract — NOT derived from generic physics checks.

    Examples:
      - Cd <= 0.02 (drag target for cruise configuration)
      - Cl >= 0.5 (minimum lift for takeoff)
      - mass_flow_inlet >= 1.0 (required mass flow rate)
      - Cd <= 0.03 AND Cd_drag_change <= 0.001 (drag + stability)
    """
    objective_id: str
    title: str
    metric_name: str  # e.g., "Cd", "Cl", "mass_flow_inlet"
    target_value: Optional[float] = None  # expected value
    target_min: Optional[float] = None  # for IN_RANGE
    target_max: Optional[float] = None  # for IN_RANGE
    tolerance: Optional[float] = None  # acceptable deviation
    operator: ComparisonOperator = ComparisonOperator.LE
    blocking: bool = True  # blocking objectives must pass; advisory objectives are warnings
    weight: float = 1.0  # for multi-objective scoring
    description: str = ""


class ObjectiveMetricValue(BaseModel):
    """Actual metric value extracted from the solver run."""
    metric_name: str
    value: Optional[float] = None
    source: str = ""  # e.g., "force_coefficients", "flow_rate", "residual"
    extracted_from: str = ""  # e.g., "forces_summary", "runtime_status"


class ObjectiveMetrics(BaseModel):
    """
    Container for all extracted objective metric values.

    These are the ACTUAL values measured from the run, to be compared
    against the ObjectiveSpec targets.
    """
    Cd: Optional[float] = None
    Cl: Optional[float] = None
    Cm: Optional[float] = None
    Cd_final: Optional[float] = None
    Cl_final: Optional[float] = None
    Cm_final: Optional[float] = None
    mass_flow_inlet: Optional[float] = None
    mass_flow_outlet: Optional[float] = None
    net_mass_flow: Optional[float] = None
    mass_imbalance_ratio: Optional[float] = None
    inlet_velocity: Optional[float] = None
    # Allow additional freeform metrics
    extra: Dict[str, float] = Field(default_factory=dict)


class ObjectiveValidationThresholds(BaseModel):
    """Tunable thresholds for objective validation."""
    # Relative tolerance for LE/GE comparisons: actual vs target
    default_relative_tolerance: float = 0.05  # 5% relative tolerance
    default_absolute_tolerance: float = 1e-4
    # For ABS_LT: max |actual - target|
    convergence_tolerance: float = 0.001
    # Advisory when True, blocking when False
    allow_advisory_objectives: bool = True
    # Missing objective spec handling
    missing_objective_spec_verbosity: str = "warn"  # "warn" | "block"


class ObjectiveCheckResult(BaseModel):
    """Result of a single objective check."""
    check_id: str
    objective_id: str
    title: str
    status: ObjectiveValidationStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    severity: str = "blocking"  # "blocking" | "advisory"
    metric_name: str = ""
    actual_value: Optional[float] = None
    target_value: Optional[float] = None
    deviation: Optional[float] = None  # actual - target


class ObjectiveValidationSummary(BaseModel):
    """Summary counts across all objective checks."""
    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class ObjectiveValidationReport(BaseModel):
    """
    Full objective validation report — the primary artifact output.

    This is the post-physics gate that validates task-specific business
    or engineering objectives. A run is not "complete" just because it
    is physically valid — it must also meet its stated objectives.

    Routing:
      - All blocking objectives PASS → can_proceed=True → state → reviewed
      - Any blocking objective FAIL → can_proceed=False → state → needs_review
      - Objective spec absent → can_proceed=False (explicit, auditable)
    """
    report_type: str = "objective_validation"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    case_status: str  # should be "physically_valid" when this runs
    session_id: str
    can_proceed: bool
    blocking_failures: int = 0
    summary: ObjectiveValidationSummary = Field(
        default_factory=lambda: ObjectiveValidationSummary(
            total_checks=0, passed=0, warnings=0, failed=0
        )
    )
    checks: List[ObjectiveCheckResult] = Field(default_factory=list)
    objectives_spec: List[ObjectiveSpec] = Field(default_factory=list)
    extracted_metrics: Optional[ObjectiveMetrics] = None
    thresholds: Optional[ObjectiveValidationThresholds] = None
    missing_objective_spec: bool = False
    missing_objective_spec_message: str = ""
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
