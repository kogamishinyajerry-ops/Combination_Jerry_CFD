"""
Core Specification Objects for AI-CFD Phase 1–3.

This package defines the 7 canonical objects that serve as the universal
language for the entire AI-CFD system. All modules read and write only
these objects — no free-text logic allowed outside of them.

Objects:
    TaskSpec        — Task definition (NL input → structured decomposition)
    ComponentSpec   — Component standard knowledge
    ProcedureSpec   — Procedure standard knowledge
    ReportSpec      — Report standard template
    EvidenceBundle  — Evidence package
    CorrectionSpec  — Correction record (the primary learning channel)
    AnalogySpec     — Analogy reasoning record
"""

from .base import SpecBase, SpecStatus, SpecScope
from .task_spec import TaskSpec, TaskType, TaskPriority, TaskDecomposition
from .component_spec import (
    ComponentSpec,
    ComponentType,
    BoundaryConditionDef,
    MeshStrategyDef,
    SolverSettingDef,
)
from .procedure_spec import (
    ProcedureSpec,
    ProcedureStep,
    ProcedureCategory,
    ExecutableTemplate,
)
from .report_spec import (
    ReportSpec,
    ReportSection,
    ReportSectionType,
    ChartRequirement,
    TableRequirement,
)
from .evidence_bundle import (
    EvidenceBundle,
    EvidenceItem,
    EvidenceType,
    EvidenceSource,
)
from .correction_spec import (
    CorrectionSpec,
    CorrectionType,
    CorrectionScope,
    CorrectionImpact,
    RootCause,
)
from .analogy_spec import (
    AnalogySpec,
    SimilarityDimension,
    SimilarityScore,
    CandidatePlan,
    TrialConstraint,
    AnalogyOutcome,
)

__all__ = [
    # Base
    "SpecBase", "SpecStatus", "SpecScope",
    # TaskSpec
    "TaskSpec", "TaskType", "TaskPriority", "TaskDecomposition",
    # ComponentSpec
    "ComponentSpec", "ComponentType", "BoundaryConditionDef",
    "MeshStrategyDef", "SolverSettingDef",
    # ProcedureSpec
    "ProcedureSpec", "ProcedureStep", "ProcedureCategory", "ExecutableTemplate",
    # ReportSpec
    "ReportSpec", "ReportSection", "ReportSectionType",
    "ChartRequirement", "TableRequirement",
    # EvidenceBundle
    "EvidenceBundle", "EvidenceItem", "EvidenceType", "EvidenceSource",
    # CorrectionSpec
    "CorrectionSpec", "CorrectionType", "CorrectionScope",
    "CorrectionImpact", "RootCause",
    # AnalogySpec
    "AnalogySpec", "SimilarityDimension", "SimilarityScore",
    "CandidatePlan", "TrialConstraint", "AnalogyOutcome",
]
