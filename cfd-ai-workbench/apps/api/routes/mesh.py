"""Mesh API routes for Step 4 wiring."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus
from core.domain.models import Artifact, Case
from core.orchestrator.events import EventRecorder
from core.orchestrator.state_machine import CaseStateMachine
from core.storage.database import get_db
from services.domain_builder import DomainBuilderService
from services.mesh_builder import MeshBuildMode, MeshBuilderService, MeshReport

router = APIRouter(prefix="/mesh", tags=["mesh"])


class MeshBuildRequest(BaseModel):
    build_mode: MeshBuildMode = Field(default=MeshBuildMode.GMSH)
    config: dict | None = Field(default=None)


class MeshBuildResponse(BaseModel):
    case_id: int
    status: str
    report: MeshReport | None = None
    message: str


class MeshQualityResponse(BaseModel):
    case_id: int
    is_ready: bool
    quality_metrics: dict | None
    readiness: dict | None
    warnings: list[str]
    blocking_issues: list[str]


class PatchMapResponse(BaseModel):
    case_id: int
    patch_map: dict | None
    exists: bool


class BuildModesResponse(BaseModel):
    modes: list[dict]


@router.post("/cases/{case_id}/build", response_model=MeshBuildResponse)
async def build_mesh(case_id: int, request: MeshBuildRequest, db: Session = Depends(get_db)) -> MeshBuildResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    if case.status not in [CaseStatus.DOMAIN_READY.value, CaseStatus.MESHED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case must be in 'domain_ready' or 'meshed' state, current: {case.status}",
        )

    domain_paths = DomainBuilderService.get_report_paths(case.project_id, case.id)
    if not domain_paths["domain_report"].exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No domain report found. Run domain builder first.")
    if not domain_paths["domain_geometry"].exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fluid domain geometry found. Run domain builder first.")

    domain_report = DomainBuilderService.load_report(case.project_id, case.id)
    service = MeshBuilderService()
    is_ready, blocking = service.validate_build_readiness(domain_report)
    if not is_ready:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Domain not ready for meshing: {', '.join(blocking)}",
        )

    event_recorder = EventRecorder(db)
    event_recorder.record_processing_start(case, "Meshing")
    try:
        report = service.build_mesh(
            case_id=case.id,
            fluid_domain_path=str(domain_paths["domain_geometry"]),
            boundary_candidates_path=str(domain_paths["boundary_candidates"]),
            region_map_path=str(domain_paths["region_map"]),
            domain_report_path=str(domain_paths["domain_report"]),
            build_mode=request.build_mode,
            mesh_config_overrides=request.config,
            output_dir=str(MeshBuilderService.get_report_paths(case.project_id, case.id)["raw_mesh"].parent),
        )
    except Exception as exc:
        event_recorder.record_processing_failed(case, "Meshing", str(exc))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Mesh building failed: {exc}")

    paths = MeshBuilderService.get_report_paths(case.project_id, case.id)
    paths["mesh_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    paths["mesh_quality"].write_text(report.quality_metrics.model_dump_json(indent=2), encoding="utf-8")
    patch_payload = {"case_id": case.id, "patches": []}
    if report.patch_map_path and Path(report.patch_map_path).exists():
        patch_payload = json.loads(Path(report.patch_map_path).read_text(encoding="utf-8"))
    paths["patch_map"].write_text(json.dumps(patch_payload, indent=2), encoding="utf-8")
    if report.build_log_path and Path(report.build_log_path).exists():
        paths["mesh_build_log"].write_text(Path(report.build_log_path).read_text(encoding="utf-8"), encoding="utf-8")
    if report.raw_mesh_path and Path(report.raw_mesh_path).exists():
        paths["raw_mesh"].write_bytes(Path(report.raw_mesh_path).read_bytes())

    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.MESH_RAW.value,
            status=ArtifactStatus.COMPLETED.value if report.summary.success else ArtifactStatus.FAILED.value,
            relative_path=f"artifacts/mesh/{paths['raw_mesh'].name}",
            file_path=str(paths["raw_mesh"]),
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.MESH_REPORT.value,
            status=ArtifactStatus.COMPLETED.value if report.summary.success else ArtifactStatus.FAILED.value,
            relative_path="artifacts/mesh/mesh_report.json",
            file_path=str(paths["mesh_report"]),
            metadata_path=str(paths["mesh_report"]),
            metadata_json={
                "build_mode": report.build_mode.value,
                "element_count": report.summary.element_count,
                "quality_gate_result": report.summary.quality_gate_result,
                "mesh_quality_path": "artifacts/mesh/mesh_quality.json",
                "patch_map_path": "artifacts/mesh/patch_map.json",
                "mesh_build_log_path": "artifacts/mesh/mesh_build_log.json",
            },
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.MESH_QUALITY.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="artifacts/mesh/mesh_quality.json",
            file_path=str(paths["mesh_quality"]),
            metadata_path=str(paths["mesh_quality"]),
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.PATCH_MAP.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="artifacts/mesh/patch_map.json",
            file_path=str(paths["patch_map"]),
            metadata_path=str(paths["patch_map"]),
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.MESH_BUILD_LOG.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="artifacts/mesh/mesh_build_log.json",
            file_path=str(paths["mesh_build_log"]),
            metadata_path=str(paths["mesh_build_log"]),
        )
    )

    if report.summary.success and report.summary.readiness.mesh_ready:
        if case.status != CaseStatus.MESHED.value:
            CaseStateMachine(db).transition(
                case=case,
                new_status=CaseStatus.MESHED,
                message=f"Mesh building complete: {request.build_mode.value}",
                metadata={
                    "build_mode": request.build_mode.value,
                    "element_count": report.summary.element_count,
                    "patch_count": report.summary.patch_count,
                },
            )
        event_recorder.record_processing_complete(case, "Meshing", metadata={"mesh_ready": True})
        response_status = "completed"
    else:
        event_recorder.record_processing_failed(
            case,
            "Meshing",
            report.summary.blocking_reason or "mesh quality gate failed",
            metadata={"mesh_ready": False},
        )
        response_status = "failed"

    return MeshBuildResponse(
        case_id=case.id,
        status=response_status,
        report=report,
        message=f"Mesh building {response_status}",
    )


@router.get("/cases/{case_id}/report", response_model=MeshReport)
async def get_mesh_report(case_id: int, db: Session = Depends(get_db)) -> MeshReport:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = MeshBuilderService.get_report_paths(case.project_id, case.id)["mesh_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No mesh report found for case {case_id}")
    return MeshBuilderService.load_report(case.project_id, case.id)


@router.get("/cases/{case_id}/quality", response_model=MeshQualityResponse)
async def get_mesh_quality(case_id: int, db: Session = Depends(get_db)) -> MeshQualityResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    paths = MeshBuilderService.get_report_paths(case.project_id, case.id)
    if not paths["mesh_report"].exists() or not paths["mesh_quality"].exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No mesh quality found for case {case_id}")
    report = MeshBuilderService.load_report(case.project_id, case.id)
    quality_metrics = json.loads(paths["mesh_quality"].read_text(encoding="utf-8"))
    return MeshQualityResponse(
        case_id=case.id,
        is_ready=report.summary.readiness.mesh_ready,
        quality_metrics=quality_metrics,
        readiness=report.summary.readiness.model_dump(mode="json"),
        warnings=report.summary.readiness.warnings,
        blocking_issues=report.summary.readiness.blocking_reasons,
    )


@router.get("/cases/{case_id}/patch-map", response_model=PatchMapResponse)
async def get_patch_map(case_id: int, db: Session = Depends(get_db)) -> PatchMapResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = MeshBuilderService.get_report_paths(case.project_id, case.id)["patch_map"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No patch map found for case {case_id}")
    return PatchMapResponse(case_id=case.id, patch_map=json.loads(path.read_text(encoding="utf-8")), exists=True)


@router.get("/modes", response_model=BuildModesResponse)
async def list_build_modes() -> BuildModesResponse:
    return BuildModesResponse(
        modes=[
            {
                "mode": mode.value,
                "name": mode.value.replace("_", " ").title(),
                "description": mode.value.replace("_", " "),
            }
            for mode in MeshBuilderService().get_supported_modes()
        ]
    )
