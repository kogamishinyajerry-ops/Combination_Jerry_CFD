"""Runner API Routes - OpenFOAM execution endpoints"""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from services.runner import RunnerService, RunConfig, RunPhase, RunStatus
from services.runner.schemas import (
    RunSessionRecord,
    # P2-M2A: new schemas
    UnifiedRunResponse,
    RunHistoryListResponse,
    RunHistoryRecord,
    RunOutcome,
    RunTriggerType,
    RuntimeErrorCategory,
    RuntimeErrorSeverity,
)


router = APIRouter(prefix="/api/v1/runner", tags=["runner"])
logger = logging.getLogger(__name__)


# --- Request/Response Schemas ---

class RunRequest(BaseModel):
    """Request to start a run"""
    run_phase: RunPhase = Field(default=RunPhase.SOLVER, description="Phase to run")
    force_run_when_not_ready: bool = Field(default=False)
    solver_name: str = Field(default="simpleFoam")
    checkmesh_timeout_seconds: int = Field(default=300, ge=10)
    solver_timeout_seconds: int = Field(default=3600, ge=60)
    allow_auto_retry: bool = Field(default=True)


class RunResponse(BaseModel):
    """Response after starting a run"""
    case_id: int
    session_id: str
    status: str
    message: str


class RunSessionResponse(BaseModel):
    """Response with run session details"""
    session_id: str
    case_id: int
    phase: str
    status: str
    started_at: str
    finished_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    exit_code: Optional[int] = None
    notes: List[str] = Field(default_factory=list)


class RuntimeStatusResponse(BaseModel):
    """Response with runtime status"""
    case_id: int
    session_id: str
    startup_status: str
    solver_started: bool
    solver_completed: bool
    diverged: bool
    last_observed_iteration: Optional[int] = None
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


class ResidualSummaryResponse(BaseModel):
    """Response with residual summary"""
    case_id: int
    session_id: str
    total_iterations: int
    convergence_hint: str
    field_records: List[dict] = Field(default_factory=list)


class SolverReadinessResponse(BaseModel):
    """Response with solver readiness status"""
    case_id: int
    solver_ready: bool
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# --- In-memory session status store (for background task tracking) ---
_pending_sessions: Dict[str, dict] = {}


# --- Global service instance ---
_runner_service: Optional[RunnerService] = None


def get_runner_service() -> RunnerService:
    """Get or create runner service instance"""
    global _runner_service
    if _runner_service is None:
        _runner_service = RunnerService()
    return _runner_service


def _check_solver_readiness(case_dir: Path, case_id: int) -> tuple[bool, list[str], list[str]]:
    """
    Check solver readiness from Step 5 generated report.

    Returns:
        Tuple of (is_ready, blocking_reasons, warnings)
    """
    blocking_reasons = []
    warnings = []

    # Look for solver_readiness.json in artifacts directory
    readiness_path = case_dir / "artifacts" / f"case_{case_id}" / "solver_readiness.json"
    if not readiness_path.exists():
        # Try alternate location
        readiness_path = case_dir / "solver_readiness.json"

    if readiness_path.exists():
        try:
            readiness_data = json.loads(readiness_path.read_text(encoding="utf-8"))
            is_ready = readiness_data.get("solver_ready", False)
            blocking_reasons = readiness_data.get("blocking_reasons", [])
            warnings = readiness_data.get("warnings", [])
            return is_ready, blocking_reasons, warnings
        except Exception as e:
            logger.warning(f"Failed to read solver_readiness.json: {e}")
            warnings.append(f"Could not read solver readiness: {e}")

    # No readiness file found - assume ready (legacy behavior)
    return True, [], ["No solver_readiness.json found, assuming ready"]


def _run_in_background(
    case_id: int,
    case_dir: Path,
    session_id: str,
    run_phase: RunPhase,
    solver_name: str,
    run_config: RunConfig,
    service: RunnerService,
):
    """Background task to execute the run."""
    try:
        _pending_sessions[session_id]["status"] = "running"

        if run_phase == RunPhase.CHECKMESH:
            record = service.run_checkmesh(
                case_id=case_id,
                case_dir=case_dir,
                run_config=run_config,
            )
        else:
            record = service.run_solver(
                case_id=case_id,
                case_dir=case_dir,
                solver_name=solver_name,
                run_config=run_config,
            )

        _pending_sessions[session_id]["status"] = "completed"
        _pending_sessions[session_id]["record"] = record.model_dump()
        _pending_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()

    except Exception as e:
        logger.error(f"Background run failed: {e}")
        _pending_sessions[session_id]["status"] = "failed"
        _pending_sessions[session_id]["error"] = str(e)
        _pending_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()


# --- Endpoints ---

@router.get("/cases/{case_id}/solver-readiness", response_model=SolverReadinessResponse)
async def get_solver_readiness(
    case_id: int,
):
    """
    Check solver readiness for a case.

    Returns readiness status from Step 5 generated report.
    """
    from services.case_planner.service import CasePlannerService

    # Get case directory
    try:
        case_paths = CasePlannerService.get_report_paths(
            project_id=1,  # TODO: Get from case metadata
            case_id=case_id,
        )
        case_dir = Path(case_paths["case_dir"])
        if not case_dir.exists():
            raise HTTPException(status_code=404, detail=f"Case directory not found: {case_dir}")
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Case not found: {str(e)}")

    is_ready, blocking_reasons, warnings = _check_solver_readiness(case_dir, case_id)

    return SolverReadinessResponse(
        case_id=case_id,
        solver_ready=is_ready,
        blocking_reasons=blocking_reasons,
        warnings=warnings,
    )


@router.post("/cases/{case_id}/run", response_model=RunResponse)
async def start_run(
    case_id: int,
    request: RunRequest,
    background_tasks: BackgroundTasks,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Start a run for a case.

    This endpoint:
    1. Checks solver readiness (from Step 5)
    2. Starts the run in background if ready
    3. Returns immediately with a session ID for polling

    Use GET /cases/{case_id}/session-status/{session_id} to check progress.
    """
    from services.case_planner.service import CasePlannerService

    # Get case directory
    try:
        case_paths = CasePlannerService.get_report_paths(
            project_id=1,  # TODO: Get from case metadata
            case_id=case_id,
        )
        case_dir = Path(case_paths["case_dir"])
        if not case_dir.exists():
            raise HTTPException(status_code=404, detail=f"Case directory not found: {case_dir}")
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Case not found: {str(e)}")

    # P0-3 FIX: Check solver readiness
    is_ready, blocking_reasons, warnings = _check_solver_readiness(case_dir, case_id)

    if not is_ready and not request.force_run_when_not_ready:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Case not ready for solver execution",
                "blocking_reasons": blocking_reasons,
                "warnings": warnings,
            },
        )

    # Create run config
    run_config = RunConfig(
        run_phase=request.run_phase,
        force_run_when_not_ready=request.force_run_when_not_ready,
        checkmesh_timeout_seconds=request.checkmesh_timeout_seconds,
        solver_timeout_seconds=request.solver_timeout_seconds,
        allow_auto_retry=request.allow_auto_retry,
    )

    # Generate session ID
    session_id = f"run_{uuid.uuid4().hex[:12]}"

    # P0-4 FIX: Initialize pending session and add background task
    _pending_sessions[session_id] = {
        "status": "pending",
        "case_id": case_id,
        "started_at": datetime.utcnow().isoformat(),
        "run_phase": request.run_phase.value,
        "solver_name": request.solver_name,
    }

    # Add background task
    background_tasks.add_task(
        _run_in_background,
        case_id=case_id,
        case_dir=case_dir,
        session_id=session_id,
        run_phase=request.run_phase,
        solver_name=request.solver_name,
        run_config=run_config,
        service=service,
    )

    return RunResponse(
        case_id=case_id,
        session_id=session_id,
        status="pending",
        message=f"Run {request.run_phase.value} started in background. Poll /session-status/{session_id} for progress.",
    )


@router.get("/cases/{case_id}/session-status/{session_id}")
async def get_session_status(
    case_id: int,
    session_id: str,
):
    """
    Get the status of a background run session.

    Returns current status and result when completed.
    """
    # Check pending sessions first
    if session_id in _pending_sessions:
        status_data = _pending_sessions[session_id]
        return {
            "session_id": session_id,
            "case_id": case_id,
            "status": status_data.get("status"),
            "started_at": status_data.get("started_at"),
            "finished_at": status_data.get("finished_at"),
            "error": status_data.get("error"),
            "record": status_data.get("record"),
        }

    # Check completed sessions in service
    service = get_runner_service()
    record = service.get_session(session_id)
    if record:
        return {
            "session_id": session_id,
            "case_id": case_id,
            "status": record.run_session.status.value,
            "started_at": record.run_session.started_at.isoformat(),
            "finished_at": record.run_session.finished_at.isoformat() if record.run_session.finished_at else None,
            "record": record.model_dump(),
        }

    raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")


@router.get("/cases/{case_id}/run-session", response_model=RunSessionResponse)
async def get_run_session(
    case_id: int,
    session_id: Optional[str] = None,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Get run session details for a case.

    If session_id is not provided, returns the most recent session.
    """
    if session_id:
        record = service.get_session(session_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    else:
        sessions = service.get_sessions_for_case(case_id)
        if not sessions:
            raise HTTPException(status_code=404, detail=f"No sessions found for case {case_id}")
        record = sessions[-1]  # Most recent

    session = record.run_session
    return RunSessionResponse(
        session_id=session.session_id,
        case_id=session.case_id,
        phase=session.phase.value,
        status=session.status.value,
        started_at=session.started_at.isoformat(),
        finished_at=session.finished_at.isoformat() if session.finished_at else None,
        duration_seconds=session.duration_seconds,
        exit_code=session.exit_code,
        notes=session.notes,
    )


@router.get("/cases/{case_id}/runtime-status", response_model=RuntimeStatusResponse)
async def get_runtime_status(
    case_id: int,
    session_id: str,
    service: RunnerService = Depends(get_runner_service),
):
    """Get runtime status for a run session"""
    record = service.get_session(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    if record.runtime_status is None:
        raise HTTPException(status_code=404, detail="Runtime status not available for this session")

    status = record.runtime_status
    return RuntimeStatusResponse(
        case_id=status.case_id,
        session_id=status.session_id,
        startup_status=status.startup_status.value,
        solver_started=status.solver_started,
        solver_completed=status.solver_completed,
        diverged=status.diverged,
        last_observed_iteration=status.last_observed_iteration,
        warnings=status.warnings,
        errors=status.errors,
    )


@router.get("/cases/{case_id}/residual-summary", response_model=ResidualSummaryResponse)
async def get_residual_summary(
    case_id: int,
    session_id: str,
    service: RunnerService = Depends(get_runner_service),
):
    """Get residual summary for a run session"""
    record = service.get_session(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    if record.residual_summary is None:
        raise HTTPException(status_code=404, detail="Residual summary not available for this session")

    summary = record.residual_summary
    return ResidualSummaryResponse(
        case_id=summary.case_id,
        session_id=summary.session_id,
        total_iterations=summary.total_iterations,
        convergence_hint=summary.convergence_hint,
        field_records=[r.model_dump() for r in summary.field_records],
    )


@router.get("/cases/{case_id}/logs/{session_id}/{log_type}")
async def get_run_log(
    case_id: int,
    session_id: str,
    log_type: str,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Get run log file.

    log_type can be: stdout, stderr, log
    """
    record = service.get_session(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    session = record.run_session

    if log_type == "stdout" and session.stdout_path:
        log_path = Path(session.stdout_path)
    elif log_type == "stderr" and session.stderr_path:
        log_path = Path(session.stderr_path)
    elif log_type == "log" and session.log_path:
        log_path = Path(session.log_path)
    else:
        raise HTTPException(status_code=404, detail=f"Log type '{log_type}' not available")

    if not log_path.exists():
        raise HTTPException(status_code=404, detail=f"Log file not found: {log_path}")

    return FileResponse(
        path=log_path,
        filename=f"{session_id}_{log_type}.txt",
        media_type="text/plain",
    )


# =============================================================================
# P2-M2A: Run History Endpoint
# =============================================================================

@router.get("/cases/{case_id}/run-history", response_model=RunHistoryListResponse)
async def get_run_history(
    case_id: int,
    service: RunnerService = Depends(get_runner_service),
):
    """
    Get run history for a case.

    Returns summary of all run attempts including:
    - Total attempts
    - Successful/failed counts
    - Last outcome
    - Detailed history records
    """
    try:
        summary = service.get_run_history_summary(case_id)
        if summary is None:
            # Return empty summary if no history
            return RunHistoryListResponse(
                case_id=case_id,
                total_attempts=0,
                successful_attempts=0,
                failed_attempts=0,
                last_outcome=None,
                history=[],
            )
        return summary
    except Exception as e:
        logger.error(f"Failed to get run history for case {case_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get run history: {str(e)}")
