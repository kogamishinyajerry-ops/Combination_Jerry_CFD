"""Reviewer API Routes - Error review and retry endpoints"""

from fastapi import APIRouter, HTTPException, Depends
from pathlib import Path
from typing import Optional, List
from pydantic import BaseModel, Field

from services.reviewer_corrector import (
    ReviewerCorrectorService,
    ReviewReport,
    RetryDecision,
    PatchRecord,
    FinalRunOutcome,
    ErrorType,
    PatchType,
)


router = APIRouter(prefix="/api/v1/reviewer", tags=["reviewer"])


# --- Request/Response Schemas ---

class ReviewReportResponse(BaseModel):
    """Response with review report"""
    report_id: str
    case_id: int
    session_id: str
    primary_error_type: str
    secondary_error_types: list[str] = Field(default_factory=list)
    retryable: str
    confidence: float
    evidence_lines: list[str] = Field(default_factory=list)
    recommended_patch_types: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    summary: str
    notes: list[str] = Field(default_factory=list)


class RetryDecisionResponse(BaseModel):
    """Response with retry decision"""
    case_id: int
    session_id: str
    should_retry: bool
    reason: str
    patch_types: list[str] = Field(default_factory=list)
    max_retry_allowed: int
    retry_count: int
    retries_remaining: int
    confidence: float


class RetryRequest(BaseModel):
    """Request to apply patches and retry"""
    patch_types: Optional[List[str]] = None
    force_retry: bool = Field(default=False, description="Force retry even if not recommended")


class RetryResponse(BaseModel):
    """Response after applying patches and retrying"""
    case_id: int
    original_session_id: str
    new_session_id: Optional[str] = None
    patches_applied: int
    patch_records: List[dict] = Field(default_factory=list)
    retry_started: bool
    message: str


class FinalOutcomeResponse(BaseModel):
    """Response with final run outcome"""
    case_id: int
    original_session_id: str
    final_session_id: Optional[str] = None
    run_success: bool
    review_status: str
    retry_attempted: bool
    retry_count: int
    retry_success: bool
    blocking_reasons: list[str] = Field(default_factory=list)
    recommended_next_step: str


# --- Global service instance ---
_reviewer_service: Optional[ReviewerCorrectorService] = None


def get_reviewer_service() -> ReviewerCorrectorService:
    """Get or create reviewer service instance"""
    global _reviewer_service
    if _reviewer_service is None:
        _reviewer_service = ReviewerCorrectorService()
    return _reviewer_service


# --- Endpoints ---

@router.get("/cases/{case_id}/review-report", response_model=ReviewReportResponse)
async def get_review_report(
    case_id: int,
    session_id: str,
    service: ReviewerCorrectorService = Depends(get_reviewer_service),
):
    """
    Get review report for a run session.

    The review report contains error classification and recommendations.
    """
    report = service.get_review_report(session_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Review report not found for session {session_id}")

    return ReviewReportResponse(
        report_id=report.report_id,
        case_id=report.case_id,
        session_id=report.session_id,
        primary_error_type=report.primary_error_type.value,
        secondary_error_types=[e.value for e in report.secondary_error_types],
        retryable=report.retryable.value,
        confidence=report.confidence,
        evidence_lines=report.evidence_lines,
        recommended_patch_types=[p.value for p in report.recommended_patch_types],
        recommended_actions=report.recommended_actions,
        summary=report.summary,
        notes=report.notes,
    )


@router.get("/cases/{case_id}/retry-decision", response_model=RetryDecisionResponse)
async def get_retry_decision(
    case_id: int,
    session_id: str,
    service: ReviewerCorrectorService = Depends(get_reviewer_service),
):
    """
    Get retry decision for a run session.

    The retry decision indicates whether automatic retry is possible.
    """
    decision = service.get_retry_decision(session_id)
    if decision is None:
        raise HTTPException(status_code=404, detail=f"Retry decision not found for session {session_id}")

    return RetryDecisionResponse(
        case_id=decision.case_id,
        session_id=decision.session_id,
        should_retry=decision.should_retry,
        reason=decision.reason,
        patch_types=[p.value for p in decision.patch_types],
        max_retry_allowed=decision.max_retry_allowed,
        retry_count=decision.retry_count,
        retries_remaining=decision.retries_remaining,
        confidence=decision.confidence,
    )


@router.post("/cases/{case_id}/retry", response_model=RetryResponse)
async def apply_patches_and_retry(
    case_id: int,
    session_id: str,
    request: RetryRequest,
    service: ReviewerCorrectorService = Depends(get_reviewer_service),
):
    """
    Apply patches and retry the run.

    This endpoint:
    1. Retrieves the review report
    2. Applies recommended patches
    3. Initiates a new run session
    """
    from services.runner import RunnerService

    # Get review report
    report = service.get_review_report(session_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Review report not found for session {session_id}")

    # Get retry decision
    decision = service.get_retry_decision(session_id)
    if decision is None:
        raise HTTPException(status_code=404, detail=f"Retry decision not found for session {session_id}")

    # Check if retry is allowed
    if not decision.should_retry and not request.force_retry:
        raise HTTPException(
            status_code=400,
            detail=f"Retry not recommended: {decision.reason}. Use force_retry=true to override."
        )

    # Determine patch types to apply
    if request.patch_types:
        patch_types = [PatchType(pt) for pt in request.patch_types]
    else:
        patch_types = decision.patch_types

    # Get case directory
    from services.case_planner.service import CasePlannerService
    case_paths = CasePlannerService.get_report_paths(project_id=1, case_id=case_id)
    case_dir = Path(case_paths["case_dir"])

    if not case_dir.exists():
        raise HTTPException(status_code=404, detail=f"Case directory not found: {case_dir}")

    # Apply patches
    patch_records = service.apply_patches(
        case_dir=case_dir,
        review_report=report,
        session_id=session_id,
        target_patch_types=patch_types,
    )

    # Start new run
    new_session_id = None
    retry_started = False

    if patch_records:
        runner = RunnerService()
        new_record = runner.run_solver(
            case_id=case_id,
            case_dir=case_dir,
            solver_name="simpleFoam",  # TODO: Get from case metadata
        )
        new_session_id = new_record.session_id
        retry_started = True

    return RetryResponse(
        case_id=case_id,
        original_session_id=session_id,
        new_session_id=new_session_id,
        patches_applied=len(patch_records),
        patch_records=[p.model_dump() for p in patch_records],
        retry_started=retry_started,
        message=f"Applied {len(patch_records)} patches. Retry {'started' if retry_started else 'not started'}.",
    )


@router.get("/cases/{case_id}/final-outcome", response_model=FinalOutcomeResponse)
async def get_final_outcome(
    case_id: int,
    session_id: str,
    service: ReviewerCorrectorService = Depends(get_reviewer_service),
):
    """
    Get final outcome summary for a case run.

    This includes success status, retry information, and recommended next steps.
    """
    # This endpoint would typically retrieve a stored FinalRunOutcome
    # For now, we'll construct it from available data

    report = service.get_review_report(session_id)
    decision = service.get_retry_decision(session_id)
    patches = service.get_patch_records(session_id)

    if report is None:
        raise HTTPException(status_code=404, detail=f"No review data found for session {session_id}")

    # Construct outcome
    run_success = report.primary_error_type == ErrorType.UNKNOWN
    retry_attempted = len(patches) > 0

    outcome = service.build_final_outcome(
        case_id=case_id,
        original_session_id=session_id,
        final_session_id=None,  # Would be populated if retry happened
        run_success=run_success,
        retry_attempted=retry_attempted,
        retry_count=decision.retry_count if decision else 0,
        retry_success=False,  # Would be populated after retry completes
    )

    return FinalOutcomeResponse(
        case_id=outcome.case_id,
        original_session_id=outcome.original_session_id,
        final_session_id=outcome.final_session_id,
        run_success=outcome.run_success,
        review_status=outcome.review_status,
        retry_attempted=outcome.retry_attempted,
        retry_count=outcome.retry_count,
        retry_success=outcome.retry_success,
        blocking_reasons=outcome.blocking_reasons,
        recommended_next_step=outcome.recommended_next_step,
    )


@router.get("/cases/{case_id}/patch-records")
async def get_patch_records(
    case_id: int,
    session_id: str,
    service: ReviewerCorrectorService = Depends(get_reviewer_service),
):
    """Get patch records for a session"""
    patches = service.get_patch_records(session_id)
    return {
        "case_id": case_id,
        "session_id": session_id,
        "patch_count": len(patches),
        "patches": [p.model_dump() for p in patches],
    }
