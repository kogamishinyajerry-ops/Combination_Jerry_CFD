"""Physical Sanity Checker Schemas - Data structures for result validation"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    """Risk level classification"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CheckSeverity(str, Enum):
    """Severity of individual sanity checks"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ConvergenceAssessment(BaseModel):
    """Assessment of solver convergence"""
    residual_declining: bool = Field(
        default=False,
        description="Whether residuals are generally declining"
    )
    blowup_detected: bool = Field(
        default=False,
        description="Whether numerical blow-up was detected"
    )
    stalled: bool = Field(
        default=False,
        description="Whether convergence has stalled"
    )
    insufficient_iterations: bool = Field(
        default=False,
        description="Whether there were too few iterations to judge"
    )
    final_residual_high: bool = Field(
        default=False,
        description="Whether final residuals are still too high"
    )
    notes: List[str] = Field(default_factory=list)


class ContinuityAssessment(BaseModel):
    """Assessment of mass continuity"""
    inlet_outlet_match: Optional[bool] = Field(
        default=None,
        description="Whether inlet/outlet flow rates match"
    )
    mass_imbalance_percent: Optional[float] = Field(
        default=None,
        description="Percentage mass imbalance if calculable"
    )
    continuity_check_available: bool = Field(
        default=False,
        description="Whether continuity check was possible for this case"
    )
    notes: List[str] = Field(default_factory=list)


class RangeAssessment(BaseModel):
    """Assessment of result value ranges"""
    pressure_range_ok: bool = Field(
        default=True,
        description="Whether pressure values are in reasonable range"
    )
    velocity_range_ok: bool = Field(
        default=True,
        description="Whether velocity values are in reasonable range"
    )
    force_coefficients_available: bool = Field(
        default=False,
        description="Whether force coefficients were extracted"
    )
    force_coefficients_ok: Optional[bool] = Field(
        default=None,
        description="Whether force coefficients are in reasonable range"
    )
    notes: List[str] = Field(default_factory=list)


class SanityCheckResult(BaseModel):
    """Result of a single sanity check"""
    check_name: str = Field(description="Name of the check")
    passed: bool = Field(description="Whether the check passed")
    severity: CheckSeverity = Field(
        default=CheckSeverity.INFO,
        description="Severity level"
    )
    message: str = Field(description="Human-readable message")
    evidence: List[str] = Field(
        default_factory=list,
        description="Supporting evidence from logs/data"
    )
    notes: List[str] = Field(
        default_factory=list,
        description="Additional notes"
    )
    recommendation: Optional[str] = Field(
        default=None,
        description="Recommended action if check failed"
    )


class SanityReport(BaseModel):
    """Complete sanity check report"""
    case_id: int
    session_id: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    # Overall assessment
    sanity_pass: bool = Field(
        description="Overall pass/fail for sanity"
    )
    risk_level: RiskLevel = Field(
        description="Overall risk level"
    )

    # Individual checks
    checks: List[SanityCheckResult] = Field(
        default_factory=list,
        description="Individual check results"
    )

    # Convergence assessment
    convergence: Optional[ConvergenceAssessment] = Field(
        default=None,
        description="Convergence assessment details"
    )

    # Continuity assessment
    continuity: Optional[ContinuityAssessment] = Field(
        default=None,
        description="Continuity assessment details"
    )

    # Range assessment
    range: Optional[RangeAssessment] = Field(
        default=None,
        description="Range assessment details"
    )

    # Issues
    blocking_reasons: List[str] = Field(
        default_factory=list,
        description="Reasons blocking acceptance"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Non-blocking warnings"
    )

    # Next steps
    recommended_next_step: Optional[str] = Field(
        default=None,
        description="Recommended next action"
    )

    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RiskFlag(BaseModel):
    """A single risk flag"""
    flag_id: str = Field(description="Unique identifier for the flag")
    category: str = Field(description="Category of the risk")
    severity: CheckSeverity = Field(description="Severity level")
    description: str = Field(description="Description of the risk")
    mitigation: Optional[str] = Field(
        default=None,
        description="Suggested mitigation"
    )
    triggered_at: datetime = Field(default_factory=datetime.utcnow)


class RiskFlagsReport(BaseModel):
    """Collection of risk flags"""
    case_id: int
    session_id: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    flags: List[RiskFlag] = Field(default_factory=list)
    overall_risk: RiskLevel = Field(description="Overall risk level")


class SanityCheckRequest(BaseModel):
    """Request to run sanity check"""
    case_id: int
    session_id: str
    skip_warnings: bool = Field(
        default=False,
        description="Skip warning-level checks"
    )


class SanityCheckResponse(BaseModel):
    """Response from sanity check"""
    case_id: int
    session_id: str
    sanity_pass: bool
    risk_level: RiskLevel
    report_path: Optional[str] = None
    flags_path: Optional[str] = None
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
