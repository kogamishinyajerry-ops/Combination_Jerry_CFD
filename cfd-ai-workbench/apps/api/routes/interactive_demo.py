"""Interactive live demo API for a single backward-facing-step case."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from services.simple_geometry.interactive_demo_mvp import (
    BackwardFacingStepInteractiveDemoService,
    InteractiveDemoError,
)


router = APIRouter(prefix="/interactive-demo", tags=["interactive-demo"])
page_router = APIRouter(include_in_schema=False)

_interactive_demo_service: BackwardFacingStepInteractiveDemoService | None = None


class InteractiveDemoSessionResponse(BaseModel):
    session_id: str
    fixture_name: str
    flow_regime: str
    mesh_profile: str
    status: str
    created_at: str
    updated_at: str
    session_dir: str
    steps: list[dict]
    active_step_id: str | None
    display: dict
    deliverables: list[dict]
    logs: list[str]
    context: dict


def get_interactive_demo_service() -> BackwardFacingStepInteractiveDemoService:
    """Return the singleton interactive demo service."""
    global _interactive_demo_service
    if _interactive_demo_service is None:
        _interactive_demo_service = BackwardFacingStepInteractiveDemoService()
    return _interactive_demo_service


@router.post("/sessions", response_model=InteractiveDemoSessionResponse)
async def create_interactive_demo_session(
    service: BackwardFacingStepInteractiveDemoService = Depends(get_interactive_demo_service),
):
    """Create one conservative backward-facing-step demo session."""
    return service.create_session()


@router.get("/sessions/{session_id}", response_model=InteractiveDemoSessionResponse)
async def get_interactive_demo_session(
    session_id: str,
    service: BackwardFacingStepInteractiveDemoService = Depends(get_interactive_demo_service),
):
    """Read the current interactive demo session state."""
    try:
        return service.get_session(session_id)
    except InteractiveDemoError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/sessions/{session_id}/steps/{step_id}", response_model=InteractiveDemoSessionResponse)
async def run_interactive_demo_step(
    session_id: str,
    step_id: str,
    service: BackwardFacingStepInteractiveDemoService = Depends(get_interactive_demo_service),
):
    """Execute one real demo step and return updated session state."""
    try:
        return service.run_step(session_id, step_id)
    except InteractiveDemoError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/reference-assets/{asset_key}")
async def get_interactive_demo_reference_asset(
    asset_key: str,
    service: BackwardFacingStepInteractiveDemoService = Depends(get_interactive_demo_service),
):
    """Serve one stage-facing reference asset used by the interactive demo UI."""
    try:
        asset_path = service.reference_asset_path(asset_key)
    except InteractiveDemoError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(asset_path)


@page_router.get("/interactive-demo")
async def serve_interactive_demo_page():
    """Serve the single-case interactive demo MVP page."""
    page_path = (
        Path(__file__).resolve().parents[3] / "docs" / "CFD_INTERACTIVE_DEMO_MVP.html"
    )
    if not page_path.exists():
        raise HTTPException(status_code=404, detail=f"Interactive demo page not found: {page_path}")
    return FileResponse(page_path)
