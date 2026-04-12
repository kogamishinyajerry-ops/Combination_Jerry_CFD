"""Schemas for the numerics validation stage and its artifact contracts."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class NumericsValidationStatus(str, Enum):
    """Verdict for numerics validation gate."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class ConvergenceMetrics(BaseModel):
    """Convergence metrics extracted from residual summary."""

    convergence_hint: str = "unknown"
    all_fields_converged: bool = False
    total_iterations: int = 0
    total_time_steps: int = 0
    fields_converged: List[str] = Field(default_factory=list)
    fields_not_converged: List[str] = Field(default_factory=list)


class RuntimeSignalMetrics(BaseModel):
    """Runtime signal metrics extracted from runtime status."""

    solver_started: bool = False
    solver_completed: bool = False
    diverged: bool = False
    timeout_occurred: bool = False
    interrupted: bool = False
    startup_status: str = "unknown"
    startup_messages: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ResidualMetrics(BaseModel):
    """Per-field residual metrics."""

    field_name: str
    initial_residual: Optional[float] = None
    final_residual: Optional[float] = None
    latest_residual: Optional[float] = None
    min_residual: Optional[float] = None
    max_residual: Optional[float] = None
    iteration_count: int = 0
    converged: bool = False


class NumericsQualityThresholds(BaseModel):
    """Configurable quality thresholds for numerics validation."""

    # Convergence thresholds
    max_final_residual: float = 1e-4
    max_initial_residual: float = 1e6
    # Divergence detection
    allow_divergence: bool = False
    # Runtime thresholds
    min_iterations: int = 0
    max_solver_time_seconds: Optional[float] = None
    # Warning thresholds
    warn_final_residual: float = 1e-3


class NumericsCheckResult(BaseModel):
    """Result of a single numerics QA check."""

    check_id: str
    title: str
    status: NumericsValidationStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class NumericsValidationSummary(BaseModel):
    """Summary of numerics validation checks."""

    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class NumericsValidationReport(BaseModel):
    """Numerics validation report artifact emitted after solver execution."""

    report_type: str = "numerics_validation"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    case_status: str
    session_id: str
    can_proceed: bool
    blocking_failures: int = 0
    summary: NumericsValidationSummary = Field(
        default_factory=lambda: NumericsValidationSummary(
            total_checks=0, passed=0, warnings=0, failed=0
        )
    )
    checks: List[NumericsCheckResult] = Field(default_factory=list)
    convergence_metrics: Optional[ConvergenceMetrics] = None
    runtime_metrics: Optional[RuntimeSignalMetrics] = None
    residual_fields: List[ResidualMetrics] = Field(default_factory=list)
    thresholds: Optional[NumericsQualityThresholds] = None
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
