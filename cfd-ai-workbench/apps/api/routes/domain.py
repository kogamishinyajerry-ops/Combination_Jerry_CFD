"""Domain Builder API routes for Step 3 wiring."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.events import EventRecorder
from core.orchestrator.state_machine import CaseStateMachine
from core.storage.database import get_db
from services.domain_builder import DomainBuilderConfig, DomainBuilderService
from services.domain_builder.schemas import BoundaryCandidate, DomainBuildMode, DomainReport, RegionMap
from services.geometry_healer import GeometryHealerService

router = APIRouter(prefix="/domain", tags=["domain"])


class DomainBuildRequest(BaseModel):
    build_mode: DomainBuildMode = Field(...)
    config: dict | None = Field(default=None)


class DomainBuildResponse(BaseModel):
    case_id: int
    status: str
    report: DomainReport | None = None
    message: str


class BuildModesResponse(BaseModel):
    modes: list[dict]


@router.post("/cases/{case_id}/build", response_model=DomainBuildResponse)
async def build_domain(case_id: int, request: DomainBuildRequest, db: Session = Depends(get_db)) -> DomainBuildResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    if case.status not in [CaseStatus.HEALED.value, CaseStatus.HEALED_WITH_ISSUES.value, CaseStatus.DOMAIN_READY.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case must be in 'healed' state first, current: {case.status}",
        )

    healed_artifact = (
        db.query(Artifact)
        .filter(
            Artifact.case_id == case.id,
            Artifact.artifact_type == ArtifactType.GEOMETRY_HEALED.value,
            Artifact.status == ArtifactStatus.COMPLETED.value,
        )
        .order_by(Artifact.created_at.desc())
        .first()
    )
    if not healed_artifact or not healed_artifact.file_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No healed geometry artifact found. Run healing first.")
    healed_geometry_path = __import__("pathlib").Path(healed_artifact.file_path)
    if not healed_geometry_path.exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No healed geometry artifact found. Run healing first.")

    heal_paths = GeometryHealerService.get_report_paths(case.project_id, case.id)

    healing_report = None
    if heal_paths["healing_report"].exists():
        healing_report = GeometryHealerService.load_report(case.project_id, case.id)

    builder = DomainBuilderService(config=DomainBuilderConfig(**(request.config or {})))
    is_ready, blocking = builder.validate_build_readiness(healing_report)
    if not is_ready:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Geometry not ready for domain building: {', '.join(blocking)}",
        )

    event_recorder = EventRecorder(db)
    event_recorder.record_processing_start(case, "Domain Build")
    report = builder.build_domain(
        case_id=case.id,
        healed_geometry_path=str(healed_geometry_path),
        build_mode=request.build_mode,
        healing_report=healing_report,
        output_dir=str(DomainBuilderService.get_report_paths(case.project_id, case.id)["domain_geometry"].parent),
    )

    paths = DomainBuilderService.get_report_paths(case.project_id, case.id)
    paths["domain_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    paths["boundary_candidates"].write_text(
        json.dumps([item.model_dump(mode="json") for item in report.boundary_candidates], indent=2),
        encoding="utf-8",
    )
    paths["region_map"].write_text(report.region_map.model_dump_json(indent=2), encoding="utf-8")

    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.FLUID_DOMAIN.value,
            status=ArtifactStatus.COMPLETED.value if report.summary.success else ArtifactStatus.FAILED.value,
            relative_path=f"artifacts/domain/{paths['domain_geometry'].name}",
            file_path=str(paths["domain_geometry"]),
            metadata_path=str(paths["domain_report"]),
            metadata_json={
                "success": report.summary.success,
                "boundary_candidate_count": report.summary.boundary_candidate_count,
                "region_count": report.summary.region_count,
                "boundary_candidates_path": "artifacts/domain/boundary_candidates.json",
                "region_map_path": "artifacts/domain/region_map.json",
            },
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.DOMAIN_REPORT.value,
            status=ArtifactStatus.COMPLETED.value if report.summary.success else ArtifactStatus.FAILED.value,
            relative_path="artifacts/domain/domain_report.json",
            file_path=str(paths["domain_report"]),
            metadata_path=str(paths["domain_report"]),
        )
    )

    if report.summary.success and case.status != CaseStatus.DOMAIN_READY.value:
        CaseStateMachine(db).transition(
            case=case,
            new_status=CaseStatus.DOMAIN_READY,
            message=f"Domain building complete: {request.build_mode.value}",
            event_type=EventType.DOMAIN_BUILD_COMPLETED,
            metadata={
                "build_mode": request.build_mode.value,
                "boundary_candidate_count": report.summary.boundary_candidate_count,
                "region_count": report.summary.region_count,
            },
        )
        event_recorder.record_processing_complete(case, "Domain Build", metadata={"success": True})
    elif not report.summary.success:
        event_recorder.record_processing_failed(case, "Domain Build", report.summary.blocking_reason or "unknown error")

    return DomainBuildResponse(
        case_id=case.id,
        status="completed" if report.summary.success else "failed",
        report=report,
        message=f"Domain building {'completed' if report.summary.success else 'failed'}",
    )


@router.get("/cases/{case_id}/report", response_model=DomainReport)
async def get_domain_report(case_id: int, db: Session = Depends(get_db)) -> DomainReport:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = DomainBuilderService.get_report_paths(case.project_id, case.id)["domain_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No domain report found for case {case_id}")
    return DomainBuilderService.load_report(case.project_id, case.id)


@router.get("/cases/{case_id}/boundaries", response_model=list[BoundaryCandidate])
async def get_boundary_candidates(case_id: int, db: Session = Depends(get_db)) -> list[BoundaryCandidate]:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = DomainBuilderService.get_report_paths(case.project_id, case.id)["domain_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No domain report found for case {case_id}")
    return DomainBuilderService.load_report(case.project_id, case.id).boundary_candidates


@router.get("/cases/{case_id}/regions", response_model=RegionMap)
async def get_region_map(case_id: int, db: Session = Depends(get_db)) -> RegionMap:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = DomainBuilderService.get_report_paths(case.project_id, case.id)["domain_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No domain report found for case {case_id}")
    return DomainBuilderService.load_report(case.project_id, case.id).region_map


@router.get("/modes", response_model=BuildModesResponse)
async def list_build_modes() -> BuildModesResponse:
    modes = [
        {
            "mode": mode.value,
            "name": mode.value.replace("_", " ").title(),
            "description": mode.value.replace("_", " "),
        }
        for mode in DomainBuildMode
    ]
    return BuildModesResponse(modes=modes)
