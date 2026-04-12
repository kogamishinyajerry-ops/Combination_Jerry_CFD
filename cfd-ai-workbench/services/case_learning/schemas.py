"""Structured schema for the Case Learning Loop MVP."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CaseKnowledgeEligibility(str, Enum):
    """Whether a case is mature enough to enter the MVP knowledge base."""

    ELIGIBLE = "eligible"
    NEEDS_MORE_VALIDATION = "needs_more_validation"
    NOT_ELIGIBLE = "not_eligible"


class CaseLearningConfidence(str, Enum):
    """Coarse confidence level for one knowledge entry."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class EvidenceArtifactRef(BaseModel):
    """Traceable artifact used to build or justify a knowledge entry."""

    artifact_role: str
    path: str
    required_for_reuse: bool = True
    note: Optional[str] = None


class CaseIdentity(BaseModel):
    """Stable identity block for one learned case."""

    fixture_name: str
    case_role: str
    case_id: Optional[int] = None
    project_id: Optional[int] = None
    geometry_id: Optional[str] = None
    report_path: Optional[str] = None
    bundle_path: Optional[str] = None
    generated_case_path: Optional[str] = None


class BoundaryConditionPattern(BaseModel):
    """Reusable BC pattern summary for planning and QA reuse."""

    boundary_roles: List[str] = Field(default_factory=list)
    condition_types: List[str] = Field(default_factory=list)
    special_runtime_patches: List[str] = Field(default_factory=list)
    summary: str


class MeshStrategySummary(BaseModel):
    """Structured mesh intent summary."""

    global_strategy: Optional[str] = None
    generator: Optional[str] = None
    structured_proxy: bool = True
    planar_2d_proxy: bool = False
    cell_counts: Dict[str, int] = Field(default_factory=dict)
    assumptions: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class NumericsSummary(BaseModel):
    """Structured numerics summary."""

    solver_name: Optional[str] = None
    turbulence_model: Optional[str] = None
    convergence_hint: Optional[str] = None
    all_fields_converged: Optional[bool] = None
    total_iterations: Optional[int] = None
    runtime_seconds: Optional[float] = None
    notes: List[str] = Field(default_factory=list)


class PhysicsValidationResult(BaseModel):
    """Physics and validation outcome summary."""

    qa_summary: Dict[str, Any] = Field(default_factory=dict)
    validation_status: str
    comparison_target: Optional[str] = Field(
        default=None,
        description="Conditional reference-comparison field. Present when the case is aligned to an external comparison target.",
    )
    comparison_status: Optional[str] = Field(
        default=None,
        description="Conditional reference-comparison field. Present when an explicit comparison layer exists.",
    )
    benchmark_reference_id: Optional[str] = Field(
        default=None,
        description="Conditional benchmark field. Present only when the case cites a benchmark reference directly.",
    )
    headline_metrics: Dict[str, Any] = Field(default_factory=dict)
    caveats: List[str] = Field(default_factory=list)


class BenchmarkStatusSummary(BaseModel):
    """General status block for benchmark and non-benchmark cases alike."""

    case_role: str = "case_record"
    is_benchmark_case: bool = False
    validation_mode: Optional[str] = None
    benchmark_reference_id: Optional[str] = None
    benchmark_reference_status: Optional[str] = None
    alignment_status: Optional[str] = None
    comparison_status: Optional[str] = None
    promotion_recommendation: str = "research_record_only"


class CaseKnowledgeEntry(BaseModel):
    """Top-level structured knowledge entry emitted by the learning loop."""

    report_type: str = "case_learning_knowledge_entry"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    entry_id: str
    eligibility: CaseKnowledgeEligibility
    confidence_level: CaseLearningConfidence
    case_identity: CaseIdentity
    geometry_family: str
    flow_domain: str
    flow_regime: str
    bc_pattern: BoundaryConditionPattern
    mesh_strategy_summary: MeshStrategySummary
    numerics_summary: NumericsSummary
    physics_validation_result: PhysicsValidationResult
    benchmark_status: BenchmarkStatusSummary = Field(default_factory=BenchmarkStatusSummary)
    success_lessons: List[str] = Field(default_factory=list)
    failure_or_limit_lessons: List[str] = Field(default_factory=list)
    applicability_boundary: List[str] = Field(default_factory=list)
    retrieval_tags: List[str] = Field(default_factory=list)
    recommended_consumers: List[str] = Field(default_factory=list)
    evidence_links: Dict[str, str] = Field(default_factory=dict)
    source_artifacts: List[EvidenceArtifactRef] = Field(default_factory=list)
    promotion_recommendation: str = "research_record_only"
    open_questions: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
