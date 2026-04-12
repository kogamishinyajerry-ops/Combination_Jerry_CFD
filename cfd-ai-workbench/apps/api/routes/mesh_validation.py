"""Mesh Validation API Routes - Mesh quality validation before solver execution."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from services.runner import RunnerService
from core.domain.enums import CaseStatus


router = APIRouter(prefix="/api/v1/cases", tags=["mesh-validation"])
logger = logging.getLogger(__name__)


# --- Request/Response Schemas ---


class MeshValidationRunRequest(BaseModel):
    """Request to run mesh validation."""
    checkmesh_output: Optional[str] = Field(
        default=None,
        description="Raw checkMesh stdout/stderr text (optional if metrics provided)",
    )
    metrics: Optional[dict] = Field(
        default=None,
        description="Pre-parsed mesh quality dict from RuntimeMonitor.check_mesh_quality()",
    )
    skip_mesh_validation_in_runner: bool = Field(
        default=False,
        description="If True, subsequent solver runs skip mesh validation (use with caution)",
    )


class MeshValidationCheckResponse(BaseModel):
    """Response for a single mesh validation check."""
    check_id: str
    title: str
    status: str
    message: str
    details: dict = Field(default_factory=dict)


class MeshValidationResponse(BaseModel):
    """Response with mesh validation results."""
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
    metrics: Optional[dict] = None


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


@router.post("/{case_id}/mesh-validation", response_model=MeshValidationResponse)
async def run_mesh_validation(
    case_id: int,
    request: MeshValidationRunRequest,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Run mesh validation for a case.

    This endpoint:
    1. Checks that the case is in a meshed state
    2. Runs the MeshValidationService to validate mesh quality
    3. Persists the mesh_validation_report artifact
    4. Transitions the case to mesh_verified if successful
    5. Returns the mesh validation verdict

    Call this after meshing and before case generation to catch mesh quality issues early.
    """
    from core.storage.database import get_db_sync

    case_status, case_dir, _project_id = _get_case_status_and_dir(case_id)

    # Validate case is in a mesh-eligible state
    eligible = {
        CaseStatus.MESHED.value,
        CaseStatus.CASE_GENERATED.value,
        CaseStatus.GENERATED_WITH_WARNINGS.value,
        CaseStatus.READY_TO_RUN.value,
        CaseStatus.NEEDS_REVIEW.value,
    }
    if case_status not in eligible:
        raise HTTPException(
            status_code=400,
            detail={
                "message": f"Case is in '{case_status}' state, not eligible for mesh validation",
                "eligible_states": sorted(eligible),
                "current_state": case_status,
            },
        )

    db = get_db_sync()
    try:
        report = service.run_mesh_validation(
            case_id=case_id,
            case_dir=case_dir,
            db=db,
            case_status=case_status,
            checkmesh_output=request.checkmesh_output,
            metrics=request.metrics,
        )
    finally:
        db.close()

    status_msg = "pass" if report.can_proceed else "fail"
    verdict = "PASS" if report.can_proceed else "FAIL"
    message = (
        f"Mesh Validation {verdict}: {report.blocking_failures} blocking failure(s), "
        f"{report.summary.passed}/{report.summary.total_checks} checks passed"
    )

    from core.storage.artifact_store import get_artifact_store

    report_path = str(get_artifact_store().get_mesh_validation_report_path(case_id))

    return MeshValidationResponse(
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
        metrics=report.metrics.model_dump(mode="json") if report.metrics else None,
    )


@router.get("/{case_id}/mesh-validation", response_model=MeshValidationResponse)
async def get_mesh_validation_report(
    case_id: int,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Get the latest mesh validation report for a case.

    Returns the most recent mesh validation report if one exists.
    """
    from core.storage.artifact_store import get_artifact_store
    from services.mesh_validation.schemas import MeshValidationReport

    store = get_artifact_store()
    report = store.load_mesh_validation_report(case_id, MeshValidationReport)

    if report is None:
        raise HTTPException(
            status_code=404,
            detail=f"No mesh validation report found for case {case_id}. Run POST /cases/{case_id}/mesh-validation first.",
        )

    status_msg = "pass" if report.can_proceed else "fail"
    verdict = "PASS" if report.can_proceed else "FAIL"
    message = (
        f"Mesh Validation {verdict}: {report.blocking_failures} blocking failure(s), "
        f"{report.summary.passed}/{report.summary.total_checks} checks passed"
    )

    report_path = str(store.get_mesh_validation_report_path(case_id))

    return MeshValidationResponse(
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
        metrics=report.metrics.model_dump(mode="json") if report.metrics else None,
    )
