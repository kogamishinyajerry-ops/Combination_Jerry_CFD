"""Physics validation schemas — physical plausibility check data structures."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PhysicsValidationStatus(str, Enum):
    """Verdict for a single physics check or overall physics validation."""
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Input metric containers
# ---------------------------------------------------------------------------

class MassBalanceMetrics(BaseModel):
    """Mass continuity and conservation metrics from the solver run."""
    net_mass_flow_inlet: Optional[float] = None  # kg/s
    net_mass_flow_outlet: Optional[float] = None  # kg/s
    mass_imbalance_ratio: Optional[float] = None  # (inlet - outlet) / inlet
    continuity_residual: Optional[float] = None
    cumulative_mass_error: Optional[float] = None
    continuity_converged: bool = False


class ForceCoefficientMetrics(BaseModel):
    """Force and coefficient metrics from forceCoeffs or forces."""
    Cd: Optional[float] = None  # Drag coefficient
    Cl: Optional[float] = None  # Lift coefficient
    Cm: Optional[float] = None  # Moment coefficient
    Cd_final: Optional[float] = None
    Cl_final: Optional[float] = None
    Cd_avg: Optional[float] = None
    Cl_avg: Optional[float] = None
    max_Cd: Optional[float] = None
    max_Cl: Optional[float] = None
    min_Cl: Optional[float] = None
    # Raw forces if available
    drag_force: Optional[float] = None  # N
    lift_force: Optional[float] = None  # N
    moment: Optional[float] = None  # Nm
    # Reference values used
    reference_area: Optional[float] = None  # m^2
    reference_length: Optional[float] = None  # m
    fluid_density: Optional[float] = None  # kg/m^3
    inlet_velocity: Optional[float] = None  # m/s


class BoundaryConsistencyMetrics(BaseModel):
    """Boundary condition consistency signals."""
    inlet_violations: List[str] = Field(default_factory=list)
    outlet_violations: List[str] = Field(default_factory=list)
    wall_violations: List[str] = Field(default_factory=list)
    symmetry_violations: List[str] = Field(default_factory=list)
    all_bc_consistent: bool = True
    bc_summary: Dict[str, str] = Field(default_factory=dict)


class NonPhysicalMarkerMetrics(BaseModel):
    """Markers for obviously non-physical solver output."""
    negative_density_cells: int = 0
    negative_pressure_cells: int = 0
    supersonic_velocity_cells: int = 0
    extreme_temperature_cells: int = 0
    NaN_fields: List[str] = Field(default_factory=list)
    # Turbulence sanity
    k_below_min: int = 0  # turbulent kinetic energy below physical floor
    epsilon_above_max: int = 0  # turbulent dissipation rate above physical ceiling
    omega_above_max: int = 0
    # Velocity sanity
    velocity_magnitude_max: Optional[float] = None  # m/s
    velocity_magnitude_avg: Optional[float] = None  # m/s
    # Residuals at end of run
    max_residual_continuity: Optional[float] = None
    max_residual_momentum: Optional[float] = None


class ResidualsForPhysics(BaseModel):
    """Final residual values used for physics sanity checks."""
    p_final: Optional[float] = None
    U_final: Optional[float] = None
    k_final: Optional[float] = None
    epsilon_final: Optional[float] = None
    omega_final: Optional[float] = None
    phi_final: Optional[float] = None


# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------

class PhysicsValidationThresholds(BaseModel):
    """Tunable thresholds for physics plausibility checks."""
    # Mass balance
    max_mass_imbalance_ratio: float = 0.01  # 1% mass imbalance
    warn_mass_imbalance_ratio: float = 0.005  # 0.5%

    # Force coefficients
    min_Cd: float = 0.0
    max_Cd: float = 10.0
    min_Cl: float = -5.0
    max_Cl: float = 5.0
    min_Cm: float = -2.0
    max_Cm: float = 2.0
    warn_Cd_change_rate: float = 0.1  # fraction change from avg to final
    warn_Cl_change_rate: float = 0.1

    # Velocity sanity
    max_velocity_mach: float = 0.3  # incompressible: 0.3 Mach ~ 100 m/s
    warn_velocity_magnitude: float = 200.0  # m/s — absolute warning threshold

    # Non-physical markers
    max_negative_density_cells: int = 0
    max_negative_pressure_cells: int = 0
    max_supersonic_cells: int = 0
    max_NaN_cells_per_field: int = 0

    # Turbulence
    min_turbulent_ke: float = 1e-10  # physical floor for k
    max_turbulent_dissipation: float = 1e8  # physical ceiling for epsilon

    # Continuity residual
    max_continuity_residual: float = 1e-3


# ---------------------------------------------------------------------------
# Check result
# ---------------------------------------------------------------------------

class PhysicsCheckResult(BaseModel):
    """Result of a single physics plausibility check."""
    check_id: str
    title: str
    status: PhysicsValidationStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    severity: str = "blocking"  # "blocking" | "advisory"


class PhysicsValidationSummary(BaseModel):
    """Summary counts across all physics checks."""
    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

class PhysicsValidationReport(BaseModel):
    """Full physics validation report — the primary artifact output."""
    report_type: str = "physics_validation"
    case_id: int
    case_status: str  # should be "numerically_valid" when this runs
    session_id: str
    can_proceed: bool  # True if no blocking failures
    blocking_failures: int = 0
    summary: PhysicsValidationSummary
    checks: List[PhysicsCheckResult] = Field(default_factory=list)
    mass_balance: Optional[MassBalanceMetrics] = None
    force_coefficients: Optional[ForceCoefficientMetrics] = None
    boundary_consistency: Optional[BoundaryConsistencyMetrics] = None
    non_physical_markers: Optional[NonPhysicalMarkerMetrics] = None
    residuals: Optional[ResidualsForPhysics] = None
    thresholds: Optional[PhysicsValidationThresholds] = None
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
