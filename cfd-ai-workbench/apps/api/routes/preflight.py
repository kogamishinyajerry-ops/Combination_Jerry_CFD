"""Preflight API Routes - Runtime readiness validation before solver execution."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from services.runner import RunnerService
from services.preflight.schemas import PreflightReport, PreflightCheck, CheckStatus
from core.domain.enums import CaseStatus


router = APIRouter(prefix="/api/v1/cases", tags=["preflight"])
logger = logging.getLogger(__name__)


# --- Request/Response Schemas ---

class PreflightRunRequest(BaseModel):
    """Request to run preflight validation."""
    physics_plan_path: Optional[str] = Field(
        default=None,
        description="Optional path to physics_plan.json artifact",
    )
    case_manifest_path: Optional[str] = Field(
        default=None,
        description="Optional path to case_manifest.json artifact",
    )
    extra_required_files: list[str] = Field(
        default_factory=list,
        description="Additional required files to check",
    )
    skip_preflight_in_runner: bool = Field(
        default=False,
        description="If True, subsequent solver runs skip preflight (use with caution)",
    )


class PreflightResponse(BaseModel):
    """Response with preflight validation results."""
    case_id: int
    can_proceed: bool
    blocking_failures: int
    total_checks: int
    passed_checks: int
    warnings: int
    status: str
    message: str
    checks: list[dict] = Field(default_factory=list)
    report_path: Optional[str] = None


class PreflightCheckResponse(BaseModel):
    """Response for a single preflight check."""
    check_id: str
    title: str
    status: str
    message: str
    details: dict = Field(default_factory=dict)


# --- Global service instance ---

_runner_service: Optional[RunnerService] = None


def get_runner_service() -> RunnerService:
    """Get or create runner service instance."""
    global _runner_service
    if _runner_service is None:
        _runner_service = RunnerService()
    return _runner_service


def _get_case_status_and_dir(case_id: int) -> tuple[str, Path, int]:
    """
    Get the current case status, case directory, and project_id.

    Returns:
        Tuple of (case_status, case_dir, project_id)

    Raises:
        HTTPException: If case not found
    """
    from services.case_planner.service import CasePlannerService
    from core.storage.database import get_db_sync
    from core.domain.models import Case

    db = get_db_sync()
    try:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise HTTPException(status_code=404, detail=f"Case {case_id} not found")
        case_status = case.status
        project_id = case.project_id
    finally:
        db.close()

    try:
        case_paths = CasePlannerService.get_report_paths(
            project_id=project_id,
            case_id=case_id,
        )
        # The foam case directory is the actual OpenFOAM case
        case_dir = case_paths.get("foam_case_dir")
        if case_dir is None:
            case_dir = CasePlannerService.get_report_paths(
                project_id=project_id, case_id=case_id
            )["foam_case_dir"]
        if not case_dir or not case_dir.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Case directory not found for case {case_id}",
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail=f"Could not resolve case directory: {str(e)}",
        )

    return case_status, case_dir, project_id


# --- Endpoints ---


@router.post("/{case_id}/preflight", response_model=PreflightResponse)
async def run_preflight(
    case_id: int,
    request: PreflightRunRequest,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Run preflight validation for a case.

    This endpoint:
    1. Checks that the case is in a valid preflight state
    2. Runs the PreflightService to validate the case directory
    3. Persists the preflight_report artifact
    4. Transitions the case to preflight_passed if successful
    5. Returns the preflight verdict

    Call this before starting a solver run to catch configuration errors early.
    """
    from core.storage.database import get_db_sync

    case_status, case_dir, _project_id = _get_case_status_and_dir(case_id)

    # Validate case is in a preflight-eligible state
    eligible = {
        CaseStatus.CASE_GENERATED.value,
        CaseStatus.GENERATED_WITH_WARNINGS.value,
        CaseStatus.READY_TO_RUN.value,
        CaseStatus.PREFLIGHT_PASSED.value,
    }
    if case_status not in eligible:
        raise HTTPException(
            status_code=400,
            detail={
                "message": f"Case is in '{case_status}' state, not eligible for preflight",
                "eligible_states": sorted(eligible),
                "current_state": case_status,
            },
        )

    physics_plan_path = Path(request.physics_plan_path) if request.physics_plan_path else None
    case_manifest_path = Path(request.case_manifest_path) if request.case_manifest_path else None

    db = get_db_sync()
    try:
        report = service.run_preflight(
            case_id=case_id,
            case_dir=case_dir,
            db=db,
            case_status=case_status,
            physics_plan_path=physics_plan_path,
            case_manifest_path=case_manifest_path,
            extra_required_files=request.extra_required_files,
        )
    finally:
        db.close()

    status_msg = "pass" if report.can_proceed else "fail"
    verdict = "PASS" if report.can_proceed else "FAIL"
    message = (
        f"Preflight {verdict}: {report.blocking_failures} blocking failure(s), "
        f"{report.summary.passed}/{report.summary.total_checks} checks passed"
    )

    from core.storage.artifact_store import get_artifact_store

    report_path = str(get_artifact_store().get_preflight_report_path(case_id))

    return PreflightResponse(
        case_id=case_id,
        can_proceed=report.can_proceed,
        blocking_failures=report.blocking_failures,
        total_checks=report.summary.total_checks,
        passed_checks=report.summary.passed,
        warnings=report.summary.warnings,
        status=status_msg,
        message=message,
        checks=[
            {
                "check_id": c.check_id,
                "title": c.title,
                "status": c.status.value,
                "message": c.message,
                "details": c.details,
            }
            for c in report.checks
        ],
        report_path=report_path if report.can_proceed else None,
    )


@router.get("/{case_id}/preflight", response_model=PreflightResponse)
async def get_preflight_report(
    case_id: int,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Get the latest preflight report for a case.

    Returns the most recent preflight report if one exists.
    """
    from core.storage.artifact_store import get_artifact_store

    store = get_artifact_store()
    report = store.load_preflight_report(case_id, PreflightReport)

    if report is None:
        raise HTTPException(
            status_code=404,
            detail=f"No preflight report found for case {case_id}. Run POST /cases/{case_id}/preflight first.",
        )

    status_msg = "pass" if report.can_proceed else "fail"
    verdict = "PASS" if report.can_proceed else "FAIL"
    message = (
        f"Preflight {verdict}: {report.blocking_failures} blocking failure(s), "
        f"{report.summary.passed}/{report.summary.total_checks} checks passed"
    )

    report_path = str(
        store.base_path / f"case_{case_id}" / "preflight" / "preflight_report.json"
    )

    return PreflightResponse(
        case_id=case_id,
        can_proceed=report.can_proceed,
        blocking_failures=report.blocking_failures,
        total_checks=report.summary.total_checks,
        passed_checks=report.summary.passed,
        warnings=report.summary.warnings,
        status=status_msg,
        message=message,
        checks=[
            {
                "check_id": c.check_id,
                "title": c.title,
                "status": c.status.value,
                "message": c.message,
                "details": c.details,
            }
            for c in report.checks
        ],
        report_path=report_path,
    )
