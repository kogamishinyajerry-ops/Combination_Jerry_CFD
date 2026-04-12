"""
Teach Loop Schemas — Data models for the end-to-end teach cycle.

These schemas capture the results of:
  1. Draft assembly + gate checks (TeachCycleResult)
  2. Correction submission + promotion assessment (CorrectionCaptureResult)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field

from core.governance.gate_engine import GateResult
from core.specs.correction_spec import CorrectionSpec

from .report_draft_schemas import ReportDraft


class PromotionCandidate(BaseModel):
    """A correction identified as a candidate for ReportSpec promotion."""

    correction_id: str = Field(description="CorrectionSpec ID")
    correction_type: str = Field(description="Type of correction")
    scope: str = Field(description="Correction scope (case/family/global)")
    description: str = Field(description="Brief description of the correction")
    target_spec_type: str = Field(
        default="ReportSpec",
        description="Spec type to promote to",
    )
    promotion_rationale: str = Field(
        default="",
        description="Why this correction should be promoted",
    )


class TeachCycleResult(BaseModel):
    """
    Result of the assemble + gate-check phase of the teach loop.

    Returned by TeachLoopService.run_teach_cycle().
    """

    # Draft
    draft: ReportDraft = Field(description="Assembled report draft")

    # Gate results
    gate_results: list[GateResult] = Field(
        default_factory=list,
        description="Results from G2-P1 and G3-P1 evaluations",
    )

    # Derived
    all_gates_passed: bool = Field(
        default=False,
        description="Whether all required gates passed",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Non-blocking warnings",
    )

    # Metadata
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


class CorrectionCaptureResult(BaseModel):
    """
    Result of the correction capture phase of the teach loop.

    Returned by TeachLoopService.submit_corrections().
    """

    # Corrections
    corrections: list[CorrectionSpec] = Field(
        default_factory=list,
        description="CorrectionSpec records generated from diff",
    )
    total_corrections: int = Field(
        default=0,
        description="Total number of corrections captured",
    )

    # Gate result
    gate_result: Optional[GateResult] = Field(
        default=None,
        description="G4-P1 (Generalizability Gate) result",
    )

    # Promotion
    promotion_candidates: list[PromotionCandidate] = Field(
        default_factory=list,
        description="Corrections eligible for ReportSpec promotion",
    )

    # Status
    pending_rationale_count: int = Field(
        default=0,
        description="Number of corrections missing engineer rationale",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Non-blocking warnings",
    )

    # Metadata
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
