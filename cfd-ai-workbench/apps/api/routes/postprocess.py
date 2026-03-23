"""Postprocess API Routes - Result extraction and sanity checking"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pathlib import Path
from typing import Optional

from services.postprocessor import (
    PostprocessorService,
    PostprocessRequest
    PostprocessResult
)
from services.physical_sanity_checker import (
    PhysicalSanityCheckerService
    SanityCheckRequest
    SanityCheckResponse
    RiskLevel
)
from core.domain.enums import CaseStatus


router = APIRouter(prefix="/api/v1/postprocess", tags=["postprocess"])


# --- Request/Response Schemas ---

class PostprocessStartRequest(BaseModel):
    """Request to start postprocessing"""
    case_id: int
    session_id: Optional[str] = None
    force: bool = False
    generate_plots: bool = True


    extract_tables: bool = False


    skip_sanity: bool = False


    skip_report: bool = False


    report_mode: str = "technical"  # technical, executive


    both


class PostprocessStatusResponse(BaseModel):
    """Response from postprocessing start"""
    case_id: int
    session_id: str
    status: str  # pending, running, completed, failed
    results_summary_path: Optional[str] = None
    key_metrics_path: Optional[str] = None
    residual_plot_path: Optional[str] = None
    sanity_report_path: Optional[str] = None
    risk_level: Optional[RiskLevel] = None
    blocking_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    message: str = ""


class SanityStatusResponse(BaseModel):
    """Response from sanity check"""
    case_id: int
    session_id: str
    sanity_pass: bool
    risk_level: RiskLevel
    blocking_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    sanity_report_path: Optional[str] = None
    risk_flags_path: Optional[str] = None


# --- Service Dependencies ---

_postprocessor_service: PostprocessorService = Depends()


physical_sanity_checker_service: PhysicalSanityCheckerService = Depends()


_reporter_service: ReporterService = Depends()


# --- Global instances ---

_postprocessor: PostprocessorService = Depends()
_physical_sanity_checker: PhysicalSanityCheckerService = Depends()
_reporter: ReporterService = Depends()


def get_postprocessor_service() -> PostprocessorService:
    global _postprocessor_service
    if _postprocessor_service is None:
        _postprocessor_service = PostprocessorService()
    return _postprocessor_service


    return _postprocessor_service


def get_sanity_checker_service() -> PhysicalSanityCheckerService:
    global _sanity_checker_service
    if _sanity_checker_service is None:
        _sanity_checker_service = PhysicalSanityCheckerService()
    return _sanity_checker_service
    return _sanity_checker_service


def get_reporter_service() -> ReporterService:
    global _reporter_service
    if _reporter_service is None:
        _reporter_service = ReporterService()
    return _reporter_service
    return _reporter_service


# --- Endpoints ---


@router.post("/cases/{case_id}/postprocess", response_model=PostprocessStatusResponse)
async def start_postprocess(
    case_id: int,
    request: PostprocessStartRequest,
    background_tasks: BackgroundTasks,
    postprocessor: PostprocessorService = Depends(get_postprocessor_service),
    sanity_checker: PhysicalSanityCheckerService = Depends(get_sanity_checker_service),
):
    """
    Start postprocessing pipeline for a case.

    This endpoint:
    1. Extracts key metrics from solver results
    2. Generates residual convergence plots
    3. Runs physical sanity checks (unless skip_sanity=True)
    4. Optionally generates report (unless skip_report=True)
    5. Returns results summary and metrics, sanity status, and optional report path
    """
    import uuid
    from datetime import datetime

    session_id = f"run_{uuid.uuid4().hex[:12]}"
    status = "pending"

    # Store in memory for status tracking
    _postprocess_sessions[session_id] = {
        "case_id": case_id,
        "status": "pending",
        "started_at": datetime.utcnow().isoformat(),
        "request": request.model_dump(),
    }

    # Run in background
    background_tasks.add_task(
        _run_postprocess_background,
        case_id=case_id,
        session_id=session_id,
        request=request,
        postprocessor_service=postprocessor,
        sanity_checker_service=sanity_checker,
    )

    return PostprocessStatusResponse(
        case_id=case_id,
        session_id=session_id,
        status="pending",
        message=f"Postprocessing started in background. Session ID: {session_id}",
    )


def _run_postprocess_background(
    case_id: int,
    session_id: str,
    request: PostprocessStartRequest,
    postprocessor_service: PostprocessorService,
    sanity_checker_service: PhysicalSanityCheckerService,
):
    """Background task for postprocessing"""
    try:
        _postprocess_sessions[session_id]["status"] = "running"

        # 1. Run postprocessor
        postprocess_result = postprocessor_service.postprocess(
            case_id=case_id,
            session_id=request.session_id or session_id,
            request=PostprocessRequest(
                case_id=case_id,
                session_id=request.session_id or session_id,
                generate_plots=request.generate_plots,
            ),
        )

        # 2. Run sanity check unless skipped
        sanity_response = None
        if not request.skip_sanity:
            sanity_response = sanity_checker_service.check_sanity(
                case_id=case_id,
                session_id=request.session_id or session_id,
                request=SanityCheckRequest(
                    case_id=case_id,
                    session_id=request.session_id or session_id,
                skip_warnings=request.skip_warnings,
            ),
            )

        # 3. Update status
        _postprocess_sessions[session_id]["status"] = "completed"
        _postprocess_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()
        _postprocess_sessions[session_id]["postprocess_result"] = postprocess_result.model_dump()
        if sanity_response:
            _postprocess_sessions[session_id]["sanity_response"] = sanity_response.model_dump()

        _postprocess_sessions[session_id]["warnings"].extend(postprocess_result.warnings)
        if sanity_response:
            _postprocess_sessions[session_id]["warnings"].extend(sanity_response.warnings)

            if postprocess_result.errors or sanity_response.errors:
                _postprocess_sessions[session_id]["errors"].extend(postprocess_result.errors)
                _postprocess_sessions[session_id]["errors"].extend(sanity_response.errors)

    except Exception as e:
        logger.error(f"Postprocessing failed: {e}")
        _postprocess_sessions[session_id]["status"] = "failed"
        _postprocess_sessions[session_id]["error"] = str(e)
        _postprocess_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()


@router.get("/cases/{case_id}/postprocess/status/{session_id}")
async def get_postprocess_status(case_id: int, session_id: str):
    """Get the status of a postprocessing run"""
    if session_id not in _postprocess_sessions:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    session_data = _postprocess_sessions[session_id]
    return {
        "session_id": session_id,
        "case_id": session_data["case_id"],
        "status": session_data["status"],
        "started_at": session_data["started_at"],
        "finished_at": session_data.get("finished_at"),
        "postprocess_result": session_data.get("postprocess_result"),
        "sanity_response": session_data.get("sanity_response"),
        "warnings": session_data.get("warnings", []),
        "errors": session_data.get("errors", []),
    }


@router.get("/cases/{case_id}/results-summary", response_model=ResultsSummaryResponse)
async def get_results_summary(
    case_id: int,
    session_id: str,
    postprocessor: PostprocessorService = Depends(get_postprocessor_service),
):
    """Get results summary for a case"""
    summary = postprocessor.load_results_summary(case_id, session_id)
    if not summary:
        raise HTTPException(status_code=404, detail=f"Results summary not found for case {case_id}, session {session_id}")

    return ResultsSummaryResponse(
        case_id=summary.case_id,
        session_id=summary.session_id,
        solver_status=summary.solver_status,
        solver_phase=summary.solver_phase,
        extracted_at=summary.extracted_at.isoformat(),
        key_metrics=summary.key_metrics.model_dump()["all_metrics"],
        residual_overview=summary.residual_overview.model_dump() if summary.residual_overview else None,
        source_artifacts=summary.source_artifacts,
        notes=summary.notes,
    )


@router.get("/cases/{case_id}/sanity-report", response_model=SanityStatusResponse)
async def get_sanity_report(
    case_id: int,
    session_id: str,
    sanity_checker: PhysicalSanityCheckerService = Depends(get_sanity_checker_service),
):
    """Get sanity report for a case"""
    report = sanity_checker.load_sanity_report(case_id, session_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Sanity report not found for case {case_id}, session {session_id}")
    return SanityStatusResponse(
        case_id=report.case_id,
        session_id=report.session_id,
        sanity_pass=report.sanity_pass,
        risk_level=report.risk_level,
        blocking_reasons=report.blocking_reasons,
        warnings=report.warnings,
        sanity_report_path=report.sanity_report_path
        risk_flags_path=report.risk_flags_path,
    )


@router.get("/cases/{case_id}/key-metrics", response_model=KeyMetricsResponse)
async def get_key_metrics(
    case_id: int,
    session_id: str,
    postprocessor: PostprocessorService = Depends(get_postprocessor_service),
):
    """Get key metrics for a case"""
    metrics = postprocessor.load_key_metrics(case_id, session_id)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"Key metrics not found for case {case_id}, session {session_id}")
    return KeyMetricsResponse(
        case_id=metrics.case_id,
        session_id=metrics.session_id,
        extracted_at=metrics.extracted_at.isoformat(),
        all_metrics=[m.model_dump() for m in metrics.all_metrics],
    )
