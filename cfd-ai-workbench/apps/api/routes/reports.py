"""Reports API Routes - Report generation"""

import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi import BaseModel
from pathlib import Path
from typing import Optional

from services.reporter import (
    ReporterService,
    ReportGenerationRequest,
    ReportGenerationResponse,
    ReportMode,
)
from services.postprocessor import PostprocessorService
from services.physical_sanity_checker import PhysicalSanityCheckerService
from core.domain.enums import CaseStatus


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


# --- Request/Response Schemas ---

class ReportStartRequest(BaseModel):
    """Request to start report generation"""
    case_id: int
    session_id: Optional[str] = None
    report_mode: ReportMode = ReportMode.BOTH
    include_executive_summary: bool = True
    include_plots: bool = True
    force_generate: bool = False


class ReportStatusResponse(BaseModel):
    """Response from report generation start"""
    case_id: int
    session_id: str
    status: str  # pending, running, completed, failed
    manifest_path: Optional[str] = None
    markdown_path: Optional[str] = None
    html_path: Optional[str] = None
    executive_summary_path: Optional[str] = None
    message: str = ""


# --- Global instances ---

_reporter_service: Optional[ReporterService] = None
_postprocessor_service: Optional[PostprocessorService] = None
_sanity_checker_service: Optional[PhysicalSanityCheckerService] = None


def get_reporter_service() -> ReporterService:
    global _reporter_service
    if _reporter_service is None:
        _reporter_service = ReporterService()
    return _reporter_service


def get_postprocessor_service() -> PostprocessorService:
    global _postprocessor_service
    if _postprocessor_service is None:
        _postprocessor_service = PostprocessorService()
    return _postprocessor_service


def get_sanity_checker_service() -> PhysicalSanityCheckerService:
    global _sanity_checker_service
    if _sanity_checker_service is None:
        _sanity_checker_service = PhysicalSanityCheckerService()
    return _sanity_checker_service


# --- Report sessions storage ---

_report_sessions: dict = {}


@router.post("/cases/{case_id}/reports/generate", response_model=ReportStatusResponse)
async def generate_report(
    case_id: int,
    request: ReportStartRequest,
    background_tasks: BackgroundTasks,
    reporter: ReporterService = Depends(get_reporter_service),
    postprocessor: PostprocessorService = Depends(get_postprocessor_service),
    sanity_checker: PhysicalSanityCheckerService = Depends(get_sanity_checker_service),
):
    """
    Generate a comprehensive report for a case.

    This endpoint:
    1. Collects artifacts from all workflow steps
    2. Generates markdown and HTML reports
    3. Optionally generates executive summary
    4. Returns paths to all generated artifacts
    """
    import uuid
    from datetime import datetime

    # Determine session ID
    session_id = request.session_id or f"report_{uuid.uuid4().hex[:12]}"

    # Store in memory
    _report_sessions[session_id] = {
        "case_id": case_id,
        "status": "pending",
        "started_at": datetime.utcnow().isoformat(),
        "request": request.model_dump(),
    }

    # Run in background
    background_tasks.add_task(
        _run_report_generation_background,
        case_id=case_id,
        session_id=session_id,
        request=request,
        reporter_service=reporter,
    )

    return ReportStatusResponse(
        case_id=case_id,
        session_id=session_id,
        status="pending",
        message=f"Report generation started in background. Session ID: {session_id}",
    )


def _run_report_generation_background(
    case_id: int,
    session_id: str,
    request: ReportStartRequest,
    reporter_service: ReporterService,
):
    """Background task for report generation"""
    try:
        _report_sessions[session_id]["status"] = "running"

        # Generate report
        response = reporter_service.generate_report(
            case_id=case_id,
            request=ReportGenerationRequest(
                case_id=case_id,
                session_id=request.session_id,
                report_mode=request.report_mode,
                include_executive_summary=request.include_executive_summary,
                include_plots=request.include_plots,
            ),
        )

        # Store result
        _report_sessions[session_id]["status"] = "completed"
        _report_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()
        _report_sessions[session_id]["response"] = response.model_dump()

    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        _report_sessions[session_id]["status"] = "failed"
        _report_sessions[session_id]["error"] = str(e)
        _report_sessions[session_id]["finished_at"] = datetime.utcnow().isoformat()


@router.get("/cases/{case_id}/reports/status/{session_id}")
async def get_report_status(case_id: int, session_id: str):
    """Get the status of a report generation run"""
    if session_id not in _report_sessions:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    return _report_sessions[session_id]


@router.get("/cases/{case_id}/reports/manifest")
async def get_report_manifest(case_id: int, reporter: ReporterService = Depends(get_reporter_service)):
    """Get report manifest for a case"""
    manifest = reporter.load_manifest(case_id)
    if not manifest:
        raise HTTPException(status_code=404, detail=f"Report manifest not found for case {case_id}")
    return manifest


@router.get("/cases/{case_id}/reports/markdown")
async def get_markdown_report(case_id: int, reporter: ReporterService = Depends(get_reporter_service)):
    """Get markdown report for a case"""
    # Find the most recent report
    manifest = reporter.load_manifest(case_id)
    if not manifest or not manifest.markdown_path:
        raise HTTPException(status_code=404, detail=f"No markdown report found for case {case_id}")

    path = Path(manifest.markdown_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Markdown report file not found: {path}")

    from fastapi.responses import FileResponse
    return FileResponse(
        path=path,
        filename=f"case_{case_id}_report.md",
        media_type="text/markdown",
    )


@router.get("/cases/{case_id}/reports/html")
async def get_html_report(case_id: int, reporter: ReporterService = Depends(get_reporter_service)):
    """Get HTML report for a case"""
    manifest = reporter.load_manifest(case_id)
    if not manifest or not manifest.html_path:
        raise HTTPException(status_code=404, detail=f"No HTML report found for case {case_id}")

    path = Path(manifest.html_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"HTML report file not found: {path}")

    from fastapi.responses import FileResponse
    return FileResponse(
        path=path,
        filename=f"case_{case_id}_report.html",
        media_type="text/html",
    )


@router.get("/cases/{case_id}/reports/executive-summary")
async def get_executive_summary(case_id: int, reporter: ReporterService = Depends(get_reporter_service)):
    """Get executive summary for a case"""
    manifest = reporter.load_manifest(case_id)
    if not manifest or not manifest.executive_summary_path:
        raise HTTPException(status_code=404, detail=f"No executive summary found for case {case_id}")

    path = Path(manifest.executive_summary_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Executive summary file not found: {path}")

    from fastapi.responses import FileResponse
    return FileResponse(
        path=path,
        filename=f"case_{case_id}_executive_summary.md",
        media_type="text/markdown",
    )
