"""Case Planner Schemas - Defines all data structures for case planning."""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

from services.geometry_intake.schemas import (
    BCStrategyArtifact,
    GeometryIntakeReport,
    GeometrySemanticsArtifact,
    InitialFieldPriorsArtifact,
    MeshStrategyArtifact,
    RepairPlanArtifact,
)


class CaseType(str, Enum):
    """OpenFOAM case types supported in v1"""
    EXTERNAL_FLOW_STEADY = "external_flow_steady"
    INTERNAL_FLOW_STEADY = "internal_flow_steady"


class TemporalMode(str, Enum):
    """Temporal modes"""
    STEADY = "steady"
    TRANSIENT_RESERVED = "transient_reserved"


class SolverType(str, Enum):
    """Solver types"""
    SIMPLE_FOAM = "simpleFoam"
    PIMPLE_FOAM_RESERVED = "pimpleFoam_reserved"


class TurbulenceModel(str, Enum):
    """Turbulence models supported in v2"""
    # RANS models
    K_EPSILON = "kEpsilon"
    K_OMEGA_SST = "kOmegaSST"
    SPALART_ALLMARAS = "SpalartAllmaras"
    LAMINAR = "laminar"
    # LES models
    LES_SMAGORINSKY = "Smagorinsky"
    LES_DYNAMIC_K_EQN = "dynamicKEqn"
    LES_K_EQN = "kEqn"


class FluidType(str, Enum):
    """Fluid types"""
    AIR = "air"
    WATER = "water"
    USER_DEFINED = "user_defined"


class BoundaryRole(str, Enum):
    """Boundary roles in OpenFOAM"""
    INLET = "inlet"
    OUTLET = "outlet"
    WALL = "wall"
    SYMMETRY = "symmetry"
    INTERFACE = "interface"
    FARFIELD = "farfield"
    EMPTY = "empty"


class FieldType(str, Enum):
    """Field types in OpenFOAM"""
    U = "U"  # Velocity
    P = "p"  # Pressure
    T = "T"  # Temperature
    NUT = "nut"  # Turbulence viscosity (eddy viscosity)
    K = "k"  # Turbulence kinetic energy
    EPSILON = "epsilon"  # Turbulence dissipation rate
    OMEGA = "omega"  # Specific dissipation rate (kOmegaSST)
    NU_TILDA = "nuTilda"  # Modified viscosity (SpalartAllmaras)
    NU_SGS = "nuSgs"  # Sub-grid scale viscosity (LES)


class BCType(str, Enum):
    """Boundary condition types"""
    FIXED_VALUE = "fixedValue"
    ZERO_GRADIENT = "zeroGradient"
    EMPTY = "empty"
    MOVING_WALL_VELOCITY = "movingWallVelocity"


class PhysicalProperties(BaseModel):
    """Physical properties for the fluid"""
    fluid_name: FluidType = Field(default=FluidType.AIR)
    density: float = Field(default=1.225, gt=0, description="Density [kg/m^3]")
    kinematic_viscosity: float = Field(default=1.5e-5, gt=0, description="Kinematic viscosity [m^2/s]")
    dynamic_viscosity: Optional[float] = Field(default=None, ge=0, description="Dynamic viscosity [Pa·s]")
    thermal_conductivity: Optional[float] = Field(default=None, gt=0)
    specific_heat: Optional[float] = Field(default=None, gt=0)
    notes: Optional[str] = Field(default=None)


class BoundaryConditionSpec(BaseModel):
    """Boundary condition specification"""
    patch_name: str
    role: BoundaryRole
    field_name: FieldType
    bc_type: BCType
    value: float
    value_reference: Optional[str] = Field(default=None)
    source_candidate_type: Optional[str] = Field(default=None)
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)
    notes: Optional[str] = Field(default=None)
    unresolved_items: List[str] = Field(default_factory=list)


class NumericalSettings(BaseModel):
    """Numerical scheme settings"""
    div_schemes_profile: str = Field(default="Gauss linear corrected")
    laplacian_profile: str = Field(default="Gauss linear corrected")
    grad_schemes_profile: str = Field(default="Gauss linear corrected")
    solver_tolerances: Dict[str, float] = Field(
        default_factory=lambda: {
            "p": 1e-6,
            "U": 1e-6,
            "k": 1e-6,
            "epsilon": 1e-6,
        }
    )
    relaxation_factors: Dict[str, float] = Field(
        default_factory=lambda: {
            "p": 0.3,
            "U": 0.7,
            "k": 0.7,
            "epsilon": 0.7,
        }
    )
    max_iterations: Optional[int] = Field(default=500, ge=1)
    notes: Optional[str] = Field(default=None)


class RuntimeSettings(BaseModel):
    """Runtime control settings"""
    start_time: float = Field(default=0.0)
    end_time: float = Field(default=1000.0)
    delta_t: Optional[float] = Field(default=None, gt=0)
    write_interval: float = Field(default=0.1)
    max_coarse_iters: Optional[int] = Field(default=None)
    max_fine_iters: Optional[int] = Field(default=None)
    end_condition: Optional[str] = Field(default=None)
    purge_write: int = Field(default=0, ge=0)
    adjust_time_step: bool = Field(default=False)
    n_correctors: int = Field(default=0, ge=0)
    notes: Optional[str] = Field(default=None)


class GeometryPlanningInputs(BaseModel):
    """Typed geometry intelligence inputs consumed during planning."""

    geometry_semantics: GeometrySemanticsArtifact
    repair_plan: RepairPlanArtifact
    mesh_strategy: MeshStrategyArtifact
    bc_strategy: BCStrategyArtifact
    initial_field_priors: InitialFieldPriorsArtifact
    geometry_intake_report: GeometryIntakeReport


class PlanningAdvisoryQuery(BaseModel):
    """Structured retrieval query used for case-learning planning hints."""

    geometry_family: Optional[str] = None
    flow_domain: Optional[str] = None
    flow_regime: Optional[str] = None
    boundary_roles: List[str] = Field(default_factory=list)
    condition_types: List[str] = Field(default_factory=list)
    special_runtime_patches: List[str] = Field(default_factory=list)


class PlanningAdvisoryMatch(BaseModel):
    """Why one learning entry matched the current planning query."""

    matched_dimensions: List[str] = Field(default_factory=list)
    boundary_roles_overlap: List[str] = Field(default_factory=list)
    condition_types_overlap: List[str] = Field(default_factory=list)
    special_runtime_patches_overlap: List[str] = Field(default_factory=list)


class PlanningAdvisoryHint(BaseModel):
    """One advisory-only planning hint sourced from a learning entry."""

    advisory_kind: str = "case_learning_planning_hint"
    source_entry_id: str
    source_fixture_name: str
    source_case_role: str
    match: PlanningAdvisoryMatch
    success_pattern: str
    known_caveat: Optional[str] = None
    applicability_boundary: List[str] = Field(default_factory=list)
    confidence_level: str
    confidence_summary: str
    evidence_summary: str
    evidence_links: Dict[str, str] = Field(default_factory=dict)
    advisory_only: bool = True


class PlanningAdvisoryBlock(BaseModel):
    """Top-level planning advisory result built from case-learning entries."""

    advisory_only: bool = True
    retrieval_mode: str = "structured_case_learning_mvp"
    status: str = "not_evaluated"
    query: PlanningAdvisoryQuery = Field(default_factory=PlanningAdvisoryQuery)
    matched_entry_ids: List[str] = Field(default_factory=list)
    hints: List[PlanningAdvisoryHint] = Field(default_factory=list)
    operator_notes: List[str] = Field(default_factory=list)


class CasePlan(BaseModel):
    """Complete case plan - the blueprint for case generation"""
    case_id: int
    case_type: CaseType
    solver: SolverType
    temporal_mode: TemporalMode
    turbulence_model: TurbulenceModel
    physical_properties: PhysicalProperties
    boundary_conditions: List[BoundaryConditionSpec]
    numerical_settings: NumericalSettings
    runtime_settings: RuntimeSettings
    mesh_inputs: Dict[str, Any] = Field(default_factory=dict)
    geometry_planning_inputs: Optional[GeometryPlanningInputs] = None
    planning_advisory: PlanningAdvisoryBlock = Field(default_factory=PlanningAdvisoryBlock)
    assumptions: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    user_inputs: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class BoundaryMappingEntry(BaseModel):
    """Boundary mapping entry from patch to OpenFOAM boundary"""
    source_patch: str
    mapped_role: BoundaryRole
    field_bcs: Dict[FieldType, BCType]
    assumptions: List[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: List[str] = Field(default_factory=list)
    unresolved_items: List[str] = Field(default_factory=list)


class BoundaryMappingReport(BaseModel):
    """Complete boundary mapping report"""
    case_id: int
    mappings: List[BoundaryMappingEntry]
    unmapped_patches: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class SolverReadiness(BaseModel):
    """Solver readiness assessment"""
    solver_ready: bool
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    missing_inputs: List[str] = Field(default_factory=list)
    unresolved_boundary_items: List[str] = Field(default_factory=list)
    required_manual_inputs: List[str] = Field(default_factory=list)
    recommended_next_step: str


class CaseGenerationSummary(BaseModel):
    """Case generation summary"""
    success: bool
    blocking_reason: Optional[str] = None
    files_generated: List[str] = Field(default_factory=list)
    unresolved_boundary_items: List[str] = Field(default_factory=list)
    solver_readiness_result: bool


class WriterRecord(BaseModel):
    """Record of a writer execution"""
    writer_name: str
    file_written: str
    success: bool
    message: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


class CaseGenerationReport(BaseModel):
    """Complete case generation report"""
    case_id: int
    started_at: datetime
    finished_at: datetime
    duration_seconds: float = Field(ge=0)
    case_plan_path: str
    generated_case_path: str
    summary: CaseGenerationSummary
    boundary_mapping_report_path: str
    solver_readiness_path: str
    writer_records: List[WriterRecord]
    metadata: Dict[str, Any] = Field(default_factory=dict)
