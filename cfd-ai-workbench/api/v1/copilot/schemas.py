"""
Copilot API — Request/Response schemas.

Clean Pydantic models for the REST API layer. These are distinct from
the internal service schemas to maintain API stability.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════
#  Nested models (defined first to avoid forward-ref issues)
# ═══════════════════════════════════════════════════════════════

class SectionModification(BaseModel):
    """A modification to a draft section."""

    section_id: str = Field(description="Section being modified")
    field: str = Field(description="Field name (explanation_text, title, order, etc.)")
    old_value: Any = Field(default=None)
    new_value: Any = Field(default=None)


class StepResultItem(BaseModel):
    """A single step result for the frontend."""

    step_id: str
    step_type: str
    description: str
    success: bool
    artifact_type: Optional[str] = None
    artifact_path: Optional[str] = None
    data: Optional[dict] = None
    explanation_draft: Optional[str] = None


class GateResultItem(BaseModel):
    """Gate result for the frontend."""

    gate_id: str
    gate_name: str
    passed: bool
    checks_passed: list[str] = Field(default_factory=list)
    checks_failed: list[str] = Field(default_factory=list)
    blocking_reasons: list[str] = Field(default_factory=list)


class DraftSectionItem(BaseModel):
    """Draft section for the frontend."""

    section_id: str
    title: str
    section_type: str
    order: int
    explanation_text: str = ""
    charts_count: int = 0
    tables_count: int = 0
    complete: bool = False


class CorrectionItem(BaseModel):
    """A correction for the frontend."""

    correction_id: str
    correction_type: str
    error_description: str
    scope: str
    impact: str
    has_rationale: bool = False


class PromotionItem(BaseModel):
    """A promotion candidate for the frontend."""

    correction_id: str
    correction_type: str
    scope: str
    description: str
    rationale: str = ""


# ═══════════════════════════════════════════════════════════════
#  Request Models
# ═══════════════════════════════════════════════════════════════

class InstructRequest(BaseModel):
    """POST /copilot/instruct — natural language instruction."""

    text: str = Field(description="Natural language instruction (CN or EN)")
    case_path: str = Field(description="Path to OpenFOAM case directory")
    session_id: Optional[str] = Field(default=None)


class TeachCycleRequest(BaseModel):
    """POST /copilot/teach-cycle — assemble draft + run gates."""

    execution_result_id: str = Field(
        description="ID of the ExecutionResult from a previous /instruct call",
    )
    report_spec_id: Optional[str] = Field(
        default=None,
        description="ReportSpec ID to use (None = default template)",
    )
    case_id: Optional[str] = Field(default=None)


class CorrectionSubmitRequest(BaseModel):
    """POST /copilot/corrections — submit engineer modifications."""

    draft_id: str = Field(description="ID of the original ReportDraft")
    modifications: list[SectionModification] = Field(
        default_factory=list,
        description="List of modifications by section",
    )
    engineer_name: Optional[str] = Field(default=None)
    rationale: str = Field(default="")


# ═══════════════════════════════════════════════════════════════
#  Response Models
# ═══════════════════════════════════════════════════════════════

class CaseStructureResponse(BaseModel):
    """GET /copilot/case/structure — case metadata."""

    case_path: str
    is_valid: bool
    fields: list[str] = Field(default_factory=list)
    patches: list[str] = Field(default_factory=list)
    time_steps: list[str] = Field(default_factory=list)
    latest_time: Optional[str] = None
    solver_name: Optional[str] = None
    turbulence_model: Optional[str] = None
    validation_errors: list[str] = Field(default_factory=list)


class InstructResponse(BaseModel):
    """Response from /copilot/instruct."""

    success: bool
    execution_id: str = Field(description="ID for referencing this execution")
    parsed_intent: str = Field(default="")
    parsed_fields: list[str] = Field(default_factory=list)
    parsed_patches: list[str] = Field(default_factory=list)
    chart_type_hint: Optional[str] = None
    parse_confidence: float = 0.0

    # Execution results
    charts_generated: int = 0
    tables_generated: int = 0
    metrics_extracted: int = 0
    explanations_generated: int = 0

    # Artifacts
    step_results: list[StepResultItem] = Field(default_factory=list)
    summary_explanation: str = ""
    warnings: list[str] = Field(default_factory=list)


class TeachCycleResponse(BaseModel):
    """Response from /copilot/teach-cycle."""

    draft_id: str
    all_gates_passed: bool
    gate_results: list[GateResultItem] = Field(default_factory=list)
    draft_sections: list[DraftSectionItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    total_charts: int = 0
    total_tables: int = 0
    chart_completeness: float = 0.0
    table_completeness: float = 0.0


class CorrectionResponse(BaseModel):
    """Response from /copilot/corrections."""

    total_corrections: int
    corrections: list[CorrectionItem] = Field(default_factory=list)
    pending_rationale_count: int = 0
    promotion_candidates: list[PromotionItem] = Field(default_factory=list)
    gate_passed: bool = False
    warnings: list[str] = Field(default_factory=list)


class GateStatusResponse(BaseModel):
    """GET /copilot/gates — all gate statuses."""

    gates: list[GateResultItem] = Field(default_factory=list)
    total_evaluated: int = 0
    total_passed: int = 0
    total_failed: int = 0
