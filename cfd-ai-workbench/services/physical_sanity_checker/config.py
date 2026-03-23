"""Physical Sanity Checker Configuration"""

from pydantic import BaseModel, Field
from typing import Dict, List, Optional


class ConvergenceThresholds(BaseModel):
    """Thresholds for convergence checks"""
    # Minimum iterations for valid assessment
    min_iterations_for_assessment: int = Field(
        default=50,
        description="Minimum iterations needed to assess convergence"
    )

    # Residual thresholds
    residual_decline_tolerance: float = Field(
        default=0e-3,
        description="Tolerance for residual stagnation detection"
    )

    max_final_residual: float = Field(
        default=1e-3,
        description="Maximum acceptable final residual"
    )

    blowup_threshold: float = Field(
        default=1e10,
        description="Threshold for blow-up detection"
    )

    stall_detection_window: int = Field(
        default=10,
        description="Number of iterations to check for stall"
    )


class ContinuityThresholds(BaseModel):
    """Thresholds for continuity/balance checks"""
    # Mass balance
    max_mass_imbalance_percent: float = Field(
        default=5.0,
        description="Maximum allowed mass imbalance percentage"
    )

    # Flow balance
    max_flow_imbalance_percent: float = Field(
        default=5.0,
        description="Maximum allowed flow imbalance percentage"
    )

    # Whether to require continuity check
    require_continuity_check: bool = Field(
        default=False,
        description="Whether continuity check is required (may not be available for all cases)"
    )


class RangeThresholds(BaseModel):
    """Thresholds for result range checks"""
    # Pressure range (Pa)
    min_pressure: float = Field(
        default=-1e8,
        description="Minimum acceptable pressure (Pa)"
    )
    max_pressure: float = Field(
        default=1e8,
        description="Maximum acceptable pressure (Pa)"
    )

    # Velocity range (m/s)
    max_velocity: float = Field(
        default=1000.0,
        description="Maximum acceptable velocity magnitude (m/s)"
    )

    # Force coefficient range
    max_drag_coefficient: float = Field(
        default=10.0,
        description="Maximum reasonable drag coefficient"
    )
    max_lift_coefficient: float = Field(
        default=10.0,
        description="Maximum reasonable lift coefficient"
    )

    # Pressure drop (Pa)
    max_pressure_drop: float = Field(
        default=1e6,
        description="Maximum reasonable pressure drop (Pa)"
    )


class RiskGradingConfig(BaseModel):
    """Configuration for risk grading"""
    # Check weights for overall risk calculation
    convergence_weight: float = Field(default=0.4)
    continuity_weight: float = Field(default=0.3)
    range_weight: float = Field(default=0.3)

    # Risk level thresholds
    low_risk_max_issues: int = Field(
        default=0,
        description="Max blocking issues for low risk"
    )
    medium_risk_max_issues: int = Field(
        default=2,
        description="Max blocking issues for medium risk"
    )


class SanityCheckConfig(BaseModel):
    """Main configuration for sanity checker service"""

    convergence: ConvergenceThresholds = Field(
        default_factory=ConvergenceThresholds
    )
    continuity: ContinuityThresholds = Field(
        default_factory=ContinuityThresholds
    )
    range: RangeThresholds = Field(
        default_factory=RangeThresholds
    )
    risk_grading: RiskGradingConfig = Field(
        default_factory=RiskGradingConfig
    )

    # Check enable/disable
    enable_convergence_check: bool = Field(default=True)
    enable_continuity_check: bool = Field(default=True)
    enable_range_check: bool = Field(default=True)

    # Logging
    log_level: str = Field(default="INFO")

    @property
    def all_thresholds(self) -> Dict[str, Dict[str, float]]:
        """Get all thresholds as a dictionary"""
        return {
            "convergence": self.convergence.model_dump(),
            "continuity": self.continuity.model_dump(),
            "range": self.range.model_dump(),
        }


# Default configuration
DEFAULT_CONFIG = SanityCheckConfig()
