"""Structured contract schemas for geometry intelligence intake."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


GEOMETRY_INTAKE_SCHEMA_VERSION = "geometry-intelligence/v1"


class StrictContractModel(BaseModel):
    """Base model for intake contracts with explicit top-level fields."""

    model_config = ConfigDict(extra="forbid")


class GeometrySemanticTag(str, Enum):
    """Semantic tags exported by geometry intelligence preprocessing."""

    INLET = "inlet"
    OUTLET = "outlet"
    WALL = "wall"
    BLADE = "blade"
    DUCT = "duct"
    STRUCTURE = "structure"
    NOISE = "noise"
    INTERFACE = "interface"
    UNKNOWN = "unknown"


class BoundaryRole(str, Enum):
    """Boundary roles consumed by the harness."""

    INLET = "inlet"
    OUTLET = "outlet"
    WALL = "wall"
    SYMMETRY = "symmetry"
    INTERFACE = "interface"
    FARFIELD = "farfield"


class MeshRefinementLevel(str, Enum):
    """Relative mesh refinement intent."""

    COARSE = "coarse"
    MEDIUM = "medium"
    FINE = "fine"
    EXTRA_FINE = "extra_fine"


class RepairActionType(str, Enum):
    """Safe geometry repair actions proposed upstream."""

    REMOVE_NOISE = "remove_noise"
    STITCH_GAP = "stitch_gap"
    PRESERVE_CLEARANCE = "preserve_clearance"
    SEAL_BOUNDARY = "seal_boundary"
    REPAIR_NON_MANIFOLD = "repair_non_manifold"
    MANUAL_REVIEW = "manual_review"


class InitialFieldDistribution(str, Enum):
    """Initial field prior distribution modes."""

    UNIFORM_SCALAR = "uniform_scalar"
    UNIFORM_VECTOR = "uniform_vector"
    HEURISTIC_PROFILE = "heuristic_profile"


class IntakeCheckStatus(str, Enum):
    """Verdict for intake checks and consumed artifacts."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class GeometryContractArtifact(StrictContractModel):
    """Shared metadata contract for all geometry-intelligence artifacts."""

    artifact_type: str
    schema_version: str = GEOMETRY_INTAKE_SCHEMA_VERSION
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    producer: str = "aircraft-cad-report"
    case_id: int
    project_id: int
    geometry_id: str
    source_artifacts: Dict[str, str] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SemanticComponent(StrictContractModel):
    """One semantically classified geometry component."""

    component_id: str
    label: Optional[str] = None
    tags: List[GeometrySemanticTag] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    cfd_relevant: bool = True
    face_count: Optional[int] = Field(default=None, ge=0)
    centroid: Optional[List[float]] = None

    @field_validator("centroid")
    @classmethod
    def _validate_centroid(cls, value: Optional[List[float]]) -> Optional[List[float]]:
        if value is not None and len(value) != 3:
            raise ValueError("centroid must contain exactly 3 coordinates")
        return value


class SemanticSummary(StrictContractModel):
    """Roll-up view of semantic classification output."""

    total_components: int = Field(ge=0)
    cfd_relevant_components: int = Field(ge=0)
    by_tag: Dict[str, int] = Field(default_factory=dict)


class GeometrySemanticsArtifact(GeometryContractArtifact):
    """Explicit semantic interpretation of repaired geometry."""

    artifact_type: Literal["geometry_semantics"] = "geometry_semantics"
    primary_flow_axis: Optional[str] = None
    components: List[SemanticComponent] = Field(default_factory=list)
    summary: SemanticSummary
    warnings: List[str] = Field(default_factory=list)


class RepairAction(StrictContractModel):
    """One planned repair or review action."""

    action_id: str
    action_type: RepairActionType
    target_component_ids: List[str] = Field(default_factory=list)
    rationale: str
    blocking: bool = False
    expected_effect: Optional[str] = None


class RepairPlanArtifact(GeometryContractArtifact):
    """Structured geometry repair intent exported from CAD intelligence."""

    artifact_type: Literal["repair_plan"] = "repair_plan"
    actions: List[RepairAction] = Field(default_factory=list)
    can_auto_execute: bool = True
    open_questions: List[str] = Field(default_factory=list)
    risk_notes: List[str] = Field(default_factory=list)


class MeshRefinementTarget(StrictContractModel):
    """One geometry-aware mesh refinement target."""

    target_id: str
    target_component_ids: List[str] = Field(default_factory=list)
    semantic_tags: List[GeometrySemanticTag] = Field(default_factory=list)
    refinement_level: MeshRefinementLevel = MeshRefinementLevel.MEDIUM
    rationale: str


class MeshStrategyArtifact(GeometryContractArtifact):
    """Runtime-consumable mesh strategy derived from geometry intelligence."""

    artifact_type: Literal["mesh_strategy"] = "mesh_strategy"
    global_strategy: str
    surface_layer_policy: Optional[str] = None
    preserve_gap_tags: List[GeometrySemanticTag] = Field(default_factory=list)
    honor_repair_constraints: bool = True
    refinement_targets: List[MeshRefinementTarget] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


class BoundaryConditionMapping(StrictContractModel):
    """One boundary mapping generated from geometry semantics."""

    boundary_id: str
    boundary_name: str
    boundary_role: BoundaryRole
    target_component_ids: List[str] = Field(default_factory=list)
    semantic_tags: List[GeometrySemanticTag] = Field(default_factory=list)
    condition_type: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    notes: List[str] = Field(default_factory=list)


class BCStrategyArtifact(GeometryContractArtifact):
    """Boundary-condition strategy contract for runtime planning."""

    artifact_type: Literal["bc_strategy"] = "bc_strategy"
    strategy_name: str
    boundary_conditions: List[BoundaryConditionMapping] = Field(default_factory=list)
    unresolved_components: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


class InitialFieldPrior(StrictContractModel):
    """One initial-field prior derived from geometry intelligence."""

    prior_id: str
    field_name: str
    distribution: InitialFieldDistribution
    region_selector: str
    semantic_tags: List[GeometrySemanticTag] = Field(default_factory=list)
    scalar_value: Optional[float] = None
    vector_value: Optional[List[float]] = None
    rationale: str

    @field_validator("vector_value")
    @classmethod
    def _validate_vector(cls, value: Optional[List[float]]) -> Optional[List[float]]:
        if value is not None and len(value) != 3:
            raise ValueError("vector_value must contain exactly 3 elements")
        return value


class InitialFieldPriorsArtifact(GeometryContractArtifact):
    """Initial condition hints derived from geometric semantics."""

    artifact_type: Literal["initial_field_priors"] = "initial_field_priors"
    priors: List[InitialFieldPrior] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


class ConsumedArtifactRecord(StrictContractModel):
    """Records whether a required intake artifact was successfully consumed."""

    artifact_type: str
    expected_path: str
    exists: bool = False
    schema_valid: Optional[bool] = None
    schema_version: Optional[str] = None
    status: IntakeCheckStatus = IntakeCheckStatus.FAILED
    message: str = ""


class GeometryIntakeCheck(StrictContractModel):
    """One validation check emitted during geometry intake."""

    check_id: str
    title: str
    status: IntakeCheckStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    severity: str = "blocking"


class GeometryIntakeSummary(StrictContractModel):
    """Summary counts for the intake report."""

    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class GeometryIntakeReport(GeometryContractArtifact):
    """Audit-ready report for geometry intelligence intake."""

    artifact_type: Literal["geometry_intake_report"] = "geometry_intake_report"
    report_type: Literal["geometry_intake_report"] = "geometry_intake_report"
    producer: str = "cfd-ai-workbench"
    case_status: str
    bundle_path: str
    consumed_artifacts: List[ConsumedArtifactRecord] = Field(default_factory=list)
    validation_checks: List[GeometryIntakeCheck] = Field(default_factory=list)
    summary: GeometryIntakeSummary = Field(default_factory=GeometryIntakeSummary)
    blocking_failures: int = 0
    warnings: List[str] = Field(default_factory=list)
    can_proceed: bool
    recommended_next_stage: str
