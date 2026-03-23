"""Case Generator API routes for Step 5 wiring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus
from core.domain.models import Artifact, Case
from core.orchestrator.events import EventRecorder
from core.orchestrator.state_machine import CaseStateMachine
from core.storage.database import get_db
from services.case_planner import CasePlannerService
from services.case_planner.schemas import CaseGenerationReport, CasePlan, SolverReadiness as PlannerSolverReadiness
from services.foam_case_generator import CaseGenerationConfig, FoamCaseGeneratorService, SolverReadiness
from services.mesh_builder.service import MeshBuilderService

router = APIRouter(prefix="/case-generator", tags=["case-generator"])


class CasePlanRequest(BaseModel):
    case_id: int
    mesh_readiness_path: str | None = None
    patch_map_path: str | None = None
    mesh_quality_path: str | None = None
    user_overrides: dict[str, Any] | None = None


class CaseGenerateRequest(BaseModel):
    case_id: int
    case_plan_path: str | None = None
    mesh_readiness_path: str | None = None
    patch_map_path: str | None = None
    output_dir: str | None = None
    overwrite: bool = False


class CasePlanResponse(BaseModel):
    case_id: int
    status: str
    plan: CasePlan | None = None
    message: str


class CaseGenerateResponse(BaseModel):
    case_id: int
    status: str
    report: CaseGenerationReport | None = None
    message: str


class SolverReadinessResponse(BaseModel):
    case_id: int
    readiness: dict | None
    exists: bool


class TemplatesResponse(BaseModel):
    templates: list[dict]


@router.post("/plan", response_model=CasePlanResponse)
async def create_case_plan_legacy(request: CasePlanRequest, db: Session = Depends(get_db)) -> CasePlanResponse:
    return await create_case_plan(request.case_id, request, db)


@router.post("/cases/{case_id}/plan", response_model=CasePlanResponse)
async def create_case_plan(case_id: int, request: CasePlanRequest, db: Session = Depends(get_db)) -> CasePlanResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    if case.status not in [CaseStatus.MESHED.value, CaseStatus.CASE_GENERATED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case must be in 'meshed' or 'case_generated' state, current: {case.status}",
        )

    mesh_paths = MeshBuilderService.get_report_paths(case.project_id, case.id)
    if not mesh_paths["mesh_report"].exists() or not mesh_paths["patch_map"].exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Step 4 mesh artifacts. Run mesh builder first.")

    planner = CasePlannerService()
    plan = planner.plan_case(
        case_id=case.id,
        mesh_readiness_path=request.mesh_readiness_path or str(mesh_paths["mesh_report"]),
        patch_map_path=request.patch_map_path or str(mesh_paths["patch_map"]),
        mesh_quality_path=request.mesh_quality_path or str(mesh_paths["mesh_quality"]),
        user_overrides=request.user_overrides,
        output_dir=str(CasePlannerService.get_report_paths(case.project_id, case.id)["case_plan"].parent),
    )

    paths = CasePlannerService.get_report_paths(case.project_id, case.id)
    plan_payload = plan.model_dump(mode="json")
    plan_payload.setdefault("metadata", {})["case_plan_path"] = str(paths["case_plan"])
    plan_payload["metadata"]["boundary_mapping_report_path"] = str(paths["boundary_mapping_report"])
    plan_payload["metadata"]["solver_readiness_path"] = str(paths["solver_readiness"])
    paths["case_plan"].write_text(json.dumps(plan_payload, indent=2), encoding="utf-8")

    db.add(
        Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.CASE_PLAN.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path="artifacts/case_generation/case_plan.json",
            file_path=str(paths["case_plan"]),
            metadata_path=str(paths["case_plan"]),
            metadata_json={
                "case_type": plan.case_type.value,
                "solver": plan.solver.value,
                "turbulence_model": plan.turbulence_model.value,
                "boundary_conditions_count": len(plan.boundary_conditions),
            },
        )
    )
    EventRecorder(db).record_info(case, "Case plan created", metadata={"solver": plan.solver.value})
    return CasePlanResponse(case_id=case.id, status="completed", plan=CasePlan.model_validate(plan_payload), message="Case plan created")


@router.post("/generate", response_model=CaseGenerateResponse)
async def generate_case_legacy(request: CaseGenerateRequest, db: Session = Depends(get_db)) -> CaseGenerateResponse:
    return await generate_case(request.case_id, request, db)


@router.post("/cases/{case_id}/generate", response_model=CaseGenerateResponse)
async def generate_case(case_id: int, request: CaseGenerateRequest, db: Session = Depends(get_db)) -> CaseGenerateResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    if case.status not in [CaseStatus.MESHED.value, CaseStatus.CASE_GENERATED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case must be in 'meshed' or 'case_generated' state, current: {case.status}",
        )

    mesh_paths = MeshBuilderService.get_report_paths(case.project_id, case.id)
    paths = CasePlannerService.get_report_paths(case.project_id, case.id)
    plan_path = Path(request.case_plan_path) if request.case_plan_path else paths["case_plan"]
    if not plan_path.exists():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No case plan found. Run case planning first.")

    generator = FoamCaseGeneratorService(config=CaseGenerationConfig(overwrite_existing=request.overwrite))
    EventRecorder(db).record_processing_start(case, "Case Generation")
    result = generator.generate_case(
        case_plan_path=str(plan_path),
        mesh_readiness_path=request.mesh_readiness_path or str(mesh_paths["mesh_report"]),
        patch_map_path=request.patch_map_path or str(mesh_paths["patch_map"]),
        output_dir=request.output_dir or str(paths["foam_case_dir"].parent),
    )

    boundary_mapping_report = result.metadata["boundary_mapping_report"]
    solver_readiness = result.metadata["solver_readiness_report"]
    generation_report = result.metadata["case_generation_report"]
    paths["boundary_mapping_report"].write_text(json.dumps(boundary_mapping_report, indent=2), encoding="utf-8")
    paths["solver_readiness"].write_text(json.dumps(solver_readiness, indent=2), encoding="utf-8")
    paths["case_generation_report"].write_text(json.dumps(generation_report, indent=2), encoding="utf-8")

    generated_case_dir = Path(result.case_directory)
    canonical_case_dir = paths["foam_case_dir"]
    if generated_case_dir != canonical_case_dir:
        if canonical_case_dir.exists():
            import shutil
            shutil.rmtree(canonical_case_dir)
        import shutil
        shutil.copytree(generated_case_dir, canonical_case_dir)
        result.case_directory = str(canonical_case_dir)
        generation_report["generated_case_path"] = str(canonical_case_dir)
        paths["case_generation_report"].write_text(json.dumps(generation_report, indent=2), encoding="utf-8")

    db.add(Artifact(case_id=case.id, artifact_type=ArtifactType.FOAM_CASE.value, status=ArtifactStatus.COMPLETED.value, relative_path="artifacts/case_generation/openfoam_case", file_path=str(canonical_case_dir)))
    db.add(Artifact(case_id=case.id, artifact_type=ArtifactType.BOUNDARY_MAPPING_REPORT.value, status=ArtifactStatus.COMPLETED.value, relative_path="artifacts/case_generation/boundary_mapping_report.json", file_path=str(paths["boundary_mapping_report"]), metadata_path=str(paths["boundary_mapping_report"])))
    db.add(Artifact(case_id=case.id, artifact_type=ArtifactType.SOLVER_READINESS.value, status=ArtifactStatus.COMPLETED.value, relative_path="artifacts/case_generation/solver_readiness.json", file_path=str(paths["solver_readiness"]), metadata_path=str(paths["solver_readiness"])))
    db.add(Artifact(case_id=case.id, artifact_type=ArtifactType.CASE_GENERATION_REPORT.value, status=ArtifactStatus.COMPLETED.value, relative_path="artifacts/case_generation/case_generation_report.json", file_path=str(paths["case_generation_report"]), metadata_path=str(paths["case_generation_report"]), metadata_json={"solver_ready": solver_readiness.get("solver_ready", False), "can_run_with_warnings": solver_readiness.get("can_run_with_warnings", False)}))

    if case.status != CaseStatus.CASE_GENERATED.value:
        CaseStateMachine(db).transition(case=case, new_status=CaseStatus.CASE_GENERATED, message="OpenFOAM case generated", metadata={"solver_ready": solver_readiness.get("solver_ready", False)})
    EventRecorder(db).record_processing_complete(case, "Case Generation", metadata={"solver_ready": solver_readiness.get("solver_ready", False)})
    return CaseGenerateResponse(case_id=case.id, status="completed", report=CaseGenerationReport.model_validate(generation_report), message="OpenFOAM case generated")


@router.get("/cases/{case_id}/plan", response_model=CasePlan)
async def get_case_plan(case_id: int, db: Session = Depends(get_db)) -> CasePlan:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = CasePlannerService.get_report_paths(case.project_id, case.id)["case_plan"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No case plan found for case {case_id}")
    return CasePlannerService.load_plan(case.project_id, case.id)


@router.get("/cases/{case_id}/report", response_model=CaseGenerationReport)
async def get_case_generation_report(case_id: int, db: Session = Depends(get_db)) -> CaseGenerationReport:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = FoamCaseGeneratorService.get_report_paths(case.project_id, case.id)["case_generation_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No case generation report found for case {case_id}")
    return FoamCaseGeneratorService.load_generation_report(case.project_id, case.id)


@router.get("/cases/{case_id}/boundary-mapping")
async def get_boundary_mapping(case_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = FoamCaseGeneratorService.get_report_paths(case.project_id, case.id)["boundary_mapping_report"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No boundary mapping report found for case {case_id}")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/cases/{case_id}/solver-readiness", response_model=SolverReadinessResponse)
async def get_solver_readiness(case_id: int, db: Session = Depends(get_db)) -> SolverReadinessResponse:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Case {case_id} not found")
    path = FoamCaseGeneratorService.get_report_paths(case.project_id, case.id)["solver_readiness"]
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No solver readiness found for case {case_id}")
    readiness = json.loads(path.read_text(encoding="utf-8"))
    return SolverReadinessResponse(case_id=case.id, readiness=readiness, exists=True)


@router.get("/templates", response_model=TemplatesResponse)
async def list_templates() -> TemplatesResponse:
    templates_dir = Path("services/case_planner/templates")
    templates: list[dict] = []
    if templates_dir.exists():
        for template in templates_dir.glob("*.yaml"):
            templates.append({"name": template.stem, "path": str(template)})
    return TemplatesResponse(templates=templates)
