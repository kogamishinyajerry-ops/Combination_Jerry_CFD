"""
Cases API endpoints.

This module provides endpoints for creating, listing, and managing CFD cases,
including file upload handling.
"""

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from core.storage.database import get_db
from core.storage.paths import get_path_manager
from core.domain.models import Case, Project, Artifact, CaseEvent
from core.domain.enums import CaseStatus, ArtifactType, EventType
from core.orchestrator.state_machine import CaseStateMachine
from core.orchestrator.events import EventRecorder
from apps.api.schemas.case import (
    CaseCreate,
    CaseUpload,
    CaseResponse,
    CaseListResponse,
    CaseDetailResponse,
    ArtifactResponse,
    CaseEventResponse,
)
from configs.settings import get_settings

router = APIRouter(prefix="/cases", tags=["cases"])
settings = get_settings()
path_manager = get_path_manager()


def _enrich_case_response(case: Case, db: Session) -> dict:
    """Enrich case response with project name."""
    response_dict = CaseResponse.model_validate(case).model_dump()
    project = db.query(Project).filter(Project.id == case.project_id).first()
    if project:
        response_dict["project_name"] = project.name
    return response_dict


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(
    case_data: CaseCreate,
    db: Session = Depends(get_db),
) -> Case:
    """
    Create a new case (without file upload).

    Args:
        case_data: Case creation data
        db: Database session

    Returns:
        Created case

    Raises:
        HTTPException: If project not found
    """
    # Verify project exists
    project = (
        db.query(Project).filter(Project.id == case_data.project_id).first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {case_data.project_id} not found",
        )

    # Create case
    case = Case(
        project_id=case_data.project_id,
        name=case_data.name,
        simulation_type=case_data.simulation_type,
        solver=case_data.solver,
        status=CaseStatus.UPLOADED.value,
        workspace_path=str(path_manager.get_case_dir(case_data.project_id, 0)),  # Temp ID
    )
    db.add(case)
    db.flush()  # Get the ID

    # Update workspace path with actual ID
    case.workspace_path = str(path_manager.get_case_dir(case.project_id, case.id))

    # Record initial event
    event = CaseEvent(
        case_id=case.id,
        event_type=EventType.UPLOAD_COMPLETED.value,
        message=f"Case '{case.name}' created",
    )
    db.add(event)

    db.commit()
    db.refresh(case)

    return case


@router.post("/upload", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def upload_case(
    name: str = Form(...),
    project_id: int = Form(...),
    file: UploadFile = File(...),
    simulation_type: Optional[str] = Form(None),
    solver: Optional[str] = Form(None),
    db: Session = Depends(get_db),
) -> Case:
    """
    Upload a CAD file and create a new case.

    Args:
        name: Case name
        project_id: Project ID
        file: Uploaded CAD file
        simulation_type: Optional simulation type
        solver: Optional solver name
        db: Database session

    Returns:
        Created case

    Raises:
        HTTPException: If project not found or file invalid
    """
    # Verify project exists
    project = (
        db.query(Project).filter(Project.id == project_id).first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )

    # Validate file extension
    filename = file.filename or "uploaded_file"
    file_ext = Path(filename).suffix.lower()
    if file_ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {settings.allowed_extensions}",
        )

    # Create case
    case = Case(
        project_id=project_id,
        name=name,
        simulation_type=simulation_type,
        solver=solver,
        status=CaseStatus.UPLOADED.value,
    )
    db.add(case)
    db.flush()  # Get the ID

    # Create workspace directory
    case_dir = path_manager.get_case_dir(project_id, case.id)
    case.workspace_path = str(case_dir)

    # Save uploaded file
    input_path = path_manager.get_case_input_path(project_id, case.id, filename)
    input_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        contents = await file.read()
        size_bytes = len(contents)
        input_path.write_bytes(contents)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}",
        )

    # Update case with file info
    case.input_file_name = filename
    case.input_file_path = str(input_path)

    # Create artifact record
    artifact = Artifact(
        case_id=case.id,
        artifact_type=ArtifactType.INPUT_FILE.value,
        relative_path=f"input/{filename}",
        size_bytes=size_bytes,
    )
    db.add(artifact)

    # Record upload event
    event_recorder = EventRecorder(db)
    event_recorder.record_upload_complete(case, filename, size_bytes)

    db.commit()
    db.refresh(case)

    return case


@router.get("", response_model=CaseListResponse)
async def list_cases(
    skip: int = 0,
    limit: int = 100,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
) -> CaseListResponse:
    """
    List all cases, optionally filtered by project.

    Args:
        skip: Number of cases to skip
        limit: Maximum number of cases to return
        project_id: Optional project filter
        db: Database session

    Returns:
        List of cases
    """
    query = db.query(Case)

    if project_id is not None:
        query = query.filter(Case.project_id == project_id)

    query = query.order_by(Case.created_at.desc())
    total = query.count()
    cases = query.offset(skip).limit(limit).all()

    case_responses = [_enrich_case_response(case, db) for case in cases]

    return CaseListResponse(
        cases=[CaseResponse(**r) for r in case_responses],
        total=total,
    )


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(
    case_id: int,
    db: Session = Depends(get_db),
) -> CaseDetailResponse:
    """
    Get detailed information about a case.

    Args:
        case_id: Case ID
        db: Database session

    Returns:
        Case details with timeline and artifacts

    Raises:
        HTTPException: If case not found
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    # Get timeline
    events = (
        db.query(CaseEvent)
        .filter(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at)
        .all()
    )

    # Get artifacts
    artifacts = (
        db.query(Artifact)
        .filter(Artifact.case_id == case_id)
        .order_by(Artifact.created_at)
        .all()
    )

    response_dict = _enrich_case_response(case, db)
    response_dict["timeline"] = [
        CaseEventResponse.model_validate(e).model_dump() for e in events
    ]
    response_dict["artifacts"] = [
        ArtifactResponse.model_validate(a).model_dump() for a in artifacts
    ]

    return CaseDetailResponse(**response_dict)


@router.get("/{case_id}/artifacts", response_model=list[ArtifactResponse])
async def list_case_artifacts(
    case_id: int,
    db: Session = Depends(get_db),
) -> list[Artifact]:
    """
    List all artifacts for a case.

    Args:
        case_id: Case ID
        db: Database session

    Returns:
        List of artifacts

    Raises:
        HTTPException: If case not found
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    artifacts = (
        db.query(Artifact)
        .filter(Artifact.case_id == case_id)
        .order_by(Artifact.created_at)
        .all()
    )

    return artifacts


@router.get("/{case_id}/timeline", response_model=list[CaseEventResponse])
async def get_case_timeline(
    case_id: int,
    db: Session = Depends(get_db),
) -> list[CaseEvent]:
    """
    Get the event timeline for a case.

    Args:
        case_id: Case ID
        db: Database session

    Returns:
        List of events in chronological order

    Raises:
        HTTPException: If case not found
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    events = (
        db.query(CaseEvent)
        .filter(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at)
        .all()
    )

    return events


@router.get("/{case_id}/input-file")
async def download_input_file(
    case_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    """
    Download the input file for a case.

    Args:
        case_id: Case ID
        db: Database session

    Returns:
        File response with the input file

    Raises:
        HTTPException: If case or file not found
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    if not case.input_file_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} has no input file",
        )

    file_path = Path(case.input_file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Input file not found at {case.input_file_path}",
        )

    return FileResponse(
        path=str(file_path),
        filename=case.input_file_name,
        media_type="application/octet-stream",
    )
