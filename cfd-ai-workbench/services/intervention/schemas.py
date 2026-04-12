"""Schemas for the advisory intervention layer."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class InterventionStage(str, Enum):
    """Stages that can trigger advisory intervention artifacts."""

    PREFLIGHT = "preflight"
    MESH_VALIDATION = "mesh_validation"
    NUMERICS_VALIDATION = "numerics_validation"
    PHYSICS_VALIDATION = "physics_validation"
    OBJECTIVE_VALIDATION = "objective_validation"
    UNKNOWN = "unknown"


class InterventionRequest(BaseModel):
    """Structured request for intervention-layer analysis."""

    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    trigger_reason: Optional[str] = None
    report_paths: Dict[str, Optional[str]] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class InterventionContext(BaseModel):
    """Structured QA context loaded for intervention analysis."""

    consumed_artifacts: Dict[str, Optional[str]] = Field(default_factory=dict)
    available_reports: List[str] = Field(default_factory=list)
    preflight_report: Optional[Dict[str, Any]] = None
    mesh_validation_report: Optional[Dict[str, Any]] = None
    numerics_validation_report: Optional[Dict[str, Any]] = None
    physics_validation_report: Optional[Dict[str, Any]] = None
    objective_validation_report: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FailureEvidence(BaseModel):
    """Evidence item extracted from deterministic QA reports."""

    source_artifact: str
    check_id: Optional[str] = None
    status: Optional[str] = None
    severity: str = "blocking"
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class RecoveryActionRecommendation(BaseModel):
    """Whitelisted recovery recommendation emitted by the advisory layer."""

    action_id: str
    title: str
    rationale: str
    priority: str = "medium"
    allowed_operator_actions: List[str] = Field(default_factory=list)
    prohibited_actions: List[str] = Field(default_factory=list)


class InterventionBrief(BaseModel):
    """Short structured brief for an intervention-triggering case."""

    report_type: str = "intervention_brief"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    trigger_reason: str
    consumed_artifacts: Dict[str, Optional[str]] = Field(default_factory=dict)
    summary: str
    blocking_failures: int = 0
    warnings_count: int = 0
    escalation_required: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class FailureAttributionReport(BaseModel):
    """Deterministic failure-attribution artifact."""

    report_type: str = "failure_attribution_report"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    primary_failure_mode: str
    attribution_summary: str
    contributing_factors: List[str] = Field(default_factory=list)
    evidence: List[FailureEvidence] = Field(default_factory=list)
    blocking_failures: int = 0
    warnings_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RecoveryRecommendation(BaseModel):
    """Advisory recovery recommendation artifact."""

    report_type: str = "recovery_recommendation"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    recommendation_summary: str
    can_attempt_recovery: bool = False
    requires_human_review: bool = True
    recommended_actions: List[RecoveryActionRecommendation] = Field(default_factory=list)
    guardrails: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EscalationReport(BaseModel):
    """Escalation narrative artifact for operator or engineer handoff."""

    report_type: str = "escalation_report"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    escalation_required: bool = True
    escalation_level: str = "operator_review"
    escalation_summary: str
    blocking_reasons: List[str] = Field(default_factory=list)
    operator_handoff: List[str] = Field(default_factory=list)
    consumed_artifacts: Dict[str, Optional[str]] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class InterventionArtifactBundle(BaseModel):
    """Bundle of advisory artifacts emitted by the intervention layer."""

    brief: InterventionBrief
    failure_attribution: FailureAttributionReport
    recovery_recommendation: RecoveryRecommendation
    escalation_report: EscalationReport


class InterventionDecisionType(str, Enum):
    """How intervention output should be surfaced at the orchestration layer."""

    ESCALATE = "escalate"
    OPERATOR_GUIDANCE = "operator_guidance"
    MONITOR_ONLY = "monitor_only"


class InterventionPolicyDecision(BaseModel):
    """Deterministic orchestration-level classification of intervention output."""

    report_type: str = "intervention_policy_decision"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    source_intervention_artifacts: Dict[str, Optional[str]] = Field(default_factory=dict)
    decision_type: InterventionDecisionType
    rationale: str
    requires_human_review: bool = True
    approved_recovery_actions: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RecoveryPlaybookRef(BaseModel):
    """A whitelisted manual playbook surfaced to the operator."""

    playbook_id: str
    title: str
    summary: str


class RecoveryPlaybookSelection(BaseModel):
    """Deterministic advisory selection of manual recovery playbooks."""

    report_type: str = "recovery_playbook_selection"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    source_policy_decision: Dict[str, Optional[str]] = Field(default_factory=dict)
    selected_playbooks: List[RecoveryPlaybookRef] = Field(default_factory=list)
    manual_next_steps: List[str] = Field(default_factory=list)
    disallowed_actions: List[str] = Field(default_factory=list)
    rationale: str
    requires_human_review: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OperatorDecisionType(str, Enum):
    """Explicit operator-facing acknowledgement choices for advisory guidance."""

    ACCEPT_MANUAL_GUIDANCE = "accept_manual_guidance"
    REQUEST_ESCALATION = "request_escalation"
    MONITOR_ONLY = "monitor_only"
    DEFER = "defer"


class OperatorIdentityProvenance(BaseModel):
    """Lightweight structured provenance for operator-facing acknowledgements."""

    user_id: Optional[str] = None
    display_name: Optional[str] = None
    identifier: Optional[str] = None
    source: Optional[str] = None
    method: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OperatorApprovalDecision(BaseModel):
    """Non-executing operator acknowledgement recorded after playbook selection."""

    report_type: str = "operator_approval_decision"
    case_id: int
    project_id: int
    stage: InterventionStage
    case_status: str
    source_recovery_playbook_selection: Dict[str, Optional[str]] = Field(default_factory=dict)
    operator_decision: OperatorDecisionType
    notes: Optional[str] = None
    requires_human_review: bool = True
    acknowledged_at: datetime = Field(default_factory=datetime.utcnow)
    acknowledged_by: Optional[str] = None
    operator_identity: Optional[OperatorIdentityProvenance] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class InterventionWorkflowVisibility(str, Enum):
    """Visibility modes for read-only intervention workflow access."""

    FULL = "full"
    REDACTED = "redacted"


class WorkflowVisibilityContext(BaseModel):
    """Trusted read-context guidance for workflow visibility shaping."""

    default_visibility: InterventionWorkflowVisibility = InterventionWorkflowVisibility.FULL
    max_visibility: InterventionWorkflowVisibility = InterventionWorkflowVisibility.FULL
    source: str = "deployment_defaults"
    method: str = "workflow_visibility_provider"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class WorkflowReadAuditBreadcrumb(BaseModel):
    """Lightweight explanation of how workflow visibility was resolved."""

    requested_visibility: Optional[InterventionWorkflowVisibility] = None
    effective_visibility: InterventionWorkflowVisibility
    trusted_default_visibility: InterventionWorkflowVisibility
    trusted_max_visibility: InterventionWorkflowVisibility
    capping_applied: bool = False
    capping_reason: Optional[str] = None
    trusted_context_source: Optional[str] = None
    trusted_context_method: Optional[str] = None
    identity_visibility: Optional[InterventionWorkflowVisibility] = None
    identity_context_source: Optional[str] = None
    advisory_only: bool = True


class InterventionWorkflowArtifact(BaseModel):
    """Read-only view of one intervention workflow artifact slot."""

    artifact_name: str
    present: bool
    artifact_path: str
    visibility: InterventionWorkflowVisibility = InterventionWorkflowVisibility.FULL
    redacted_fields: List[str] = Field(default_factory=list)
    report_type: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None


class InterventionWorkflowSnapshot(BaseModel):
    """Read-only aggregation of the advisory intervention workflow for one case."""

    case_id: int
    advisory_only: bool = True
    visibility: InterventionWorkflowVisibility = InterventionWorkflowVisibility.FULL
    existing_artifacts: List[str] = Field(default_factory=list)
    missing_artifacts: List[str] = Field(default_factory=list)
    artifacts: Dict[str, InterventionWorkflowArtifact] = Field(default_factory=dict)
    latest_operator_decision_summary: Optional[Dict[str, Any]] = None
    latest_operator_provenance_summary: Optional[Dict[str, Any]] = None
    human_review_required: bool = False
    read_audit: Optional[WorkflowReadAuditBreadcrumb] = None
