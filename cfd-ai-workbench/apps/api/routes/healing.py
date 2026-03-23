"""Healing API routes for Step 3 wiring."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case, CaseEvent
from core.orchestrator.events import EventRecorder
from core.orchestrator.state_machine import CaseStateMachine
from core.storage.database import get_db
from services.cad_quality_gate.service import CadQualityGateService
from services.geometry_healer import GeometryHealerConfig, GeometryHealerService
from services.geometry_healer.schemas import HealingActionType, HealingReport

router = APIRouter(prefix="/healing", tags=["healing"])


class HealingRequest(BaseModel):
    action_plan: list[HealingActionType] | None = Field(default=None)
    config: dict | None = Field(default=None)


class HealingResponse(BaseModel):
    case_id: int
    status: str
    report: HealingReport | None = None
    message: str


class AvailableActionsResponse(BaseModel):
    actions: list[dict]


@router.post("/cases/{case_id}/run", response_model=HealingResponse)
async def run_healing(case_id: int, request: HealingRequest, db: Session = Depends(get_db)) -> HealingResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    if case.status not in [CaseStatus.CAD_CHECKED.value, CaseStatus.HEALED.value, CaseStatus.HEALED_WITH_ISSUES.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case must be in 'cad_checked', 'healed' or 'healed_with_issues' state, current: {case.status}",
        )
    if not case.input_file_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Case has no input file")

    quality_report = None
    quality_path = CadQualityGateService.get_report_paths(case.project_id, case.id)["quality_report"]
    if quality_path.exists():
        quality_report = CadQualityGateService.load_report(case.project_id, case.id)

    event_recorder = EventRecorder(db)
    event_recorder.record_processing_start(case, "Healing")

    healer = GeometryHealerService(config=GeometryHealerConfig(**(request.config or {})))
    report = healer.heal_geometry(
        case_id=case.id,
        cad_geometry_path=case.input_file_path,
        quality_report=quality_report,
        output_dir=str(GeometryHealerService.get_report_paths(case.project_id, case.id)["healed_geometry"].parent),
        action_plan=request.action_plan,
    )

    paths = GeometryHealerService.get_report_paths(case.project_id, case.id)
    paths["healing_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    residual_payload = {
        "case_id": case.id,
        "residual_readiness": report.summary.residual_readiness,
        "blocking_failures": report.summary.blocking_failures,
        "issues_remaining": report.summary.issues_remaining,
    }
    paths["residual_report"].write_text(__import__("json").dumps(residual_payload, indent=2), encoding="utf-8")

    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.GEOMETRY_HEALED.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path=f"artifacts/healing/{paths['healed_geometry'].name}",
            file_path=str(paths["healed_geometry"]),
        )
    )
    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.HEALING_REPORT.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="artifacts/healing/healing_report.json",
            file_path=str(paths["healing_report"]),
            metadata_path=str(paths["healing_report"]),
            metadata_json={
                "residual_readiness": report.summary.residual_readiness,
                "issues_remaining": report.summary.issues_remaining,
                "residual_report_path": "artifacts/healing/residual_issue_report.json",
            },
        )
    )

    state_machine = CaseStateMachine(db)
    next_status = CaseStatus.HEALED if report.summary.residual_readiness else CaseStatus.HEALED_WITH_ISSUES
    state_machine.transition(
        case=case,
        new_status=next_status,
        message=f"Geometry healing complete: {report.summary.geometry_stability.value}",
        event_type=EventType.HEALING_COMPLETED if report.summary.residual_readiness else EventType.HEALING_PARTIAL,
        metadata={
            "residual_readiness": report.summary.residual_readiness,
            "issues_remaining": report.summary.issues_remaining,
        },
    )
    event_recorder.record_processing_complete(case, "Healing", metadata={"residual_readiness": report.summary.residual_readiness})

    return HealingResponse(
        case_id=case.id,
        status="completed",
        report=report,
        message=f"Healing completed: {report.summary.geometry_stability.value}",
    )


@router.get("/cases/{case_id}/report", response_model=HealingReport)
async def get_healing_report(case_id: int, db: Session = Depends(get_db)) -> HealingReport:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = GeometryHealerService.get_report_paths(case.project_id, case.id)["healing_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No healing report found for case {case_id}")
    return GeometryHealerService.load_report(case.project_id, case.id)


@router.get("/actions", response_model=AvailableActionsResponse)
async def list_healing_actions() -> AvailableActionsResponse:
    actions = [
        {
            "type": action.value,
            "name": action.value.replace("_", " ").title(),
            "description": action.value.replace("_", " "),
        }
        for action in HealingActionType
    ]
    return AvailableActionsResponse(actions=actions)
