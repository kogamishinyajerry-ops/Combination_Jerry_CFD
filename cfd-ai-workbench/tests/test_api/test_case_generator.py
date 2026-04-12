"""API tests for integrated Step 5 planning and case generation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from core.domain.enums import ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case, CaseEvent, Project


GEOMETRY_ID = "geom-001"


@pytest.fixture
def client(db_session):
    from core.storage.database import get_db

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def meshed_case(db_session):
    project = Project(name="Case Gen Project", description="For Step 5 tests")
    db_session.add(project)
    db_session.flush()
    case = Case(
        project_id=project.id,
        name="Case Gen Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": GEOMETRY_ID},
    )
    db_session.add(case)
    db_session.commit()
    return project, case


@pytest.fixture
def step5_paths(tmp_path, monkeypatch):
    from services.case_planner.service import CasePlannerService
    from services.foam_case_generator.service import FoamCaseGeneratorService
    from services.mesh_builder.service import MeshBuilderService

    mesh_dir = tmp_path / "mesh"
    step5_dir = tmp_path / "case_generation"
    geometry_dir = tmp_path / "geometry_intake"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    step5_dir.mkdir(parents=True, exist_ok=True)
    geometry_dir.mkdir(parents=True, exist_ok=True)

    mesh_paths = {
        "mesh_report": mesh_dir / "mesh_report.json",
        "mesh_quality": mesh_dir / "mesh_quality.json",
        "patch_map": mesh_dir / "patch_map.json",
        "mesh_build_log": mesh_dir / "mesh_build_log.json",
        "raw_mesh": mesh_dir / "mesh_1.msh",
    }
    planning_paths = {
        "case_plan": step5_dir / "case_plan.json",
        "physics_plan": step5_dir / "physics_plan.json",
        "case_manifest": step5_dir / "case_manifest.json",
        "boundary_mapping_report": step5_dir / "boundary_mapping_report.json",
        "solver_readiness": step5_dir / "solver_readiness.json",
        "case_generation_report": step5_dir / "case_generation_report.json",
        "foam_case_dir": step5_dir / "openfoam_case",
    }
    geometry_paths = {
        "bundle_dir": geometry_dir,
        "geometry_semantics": geometry_dir / "geometry_semantics.json",
        "repair_plan": geometry_dir / "repair_plan.json",
        "mesh_strategy": geometry_dir / "mesh_strategy.json",
        "bc_strategy": geometry_dir / "bc_strategy.json",
        "initial_field_priors": geometry_dir / "initial_field_priors.json",
        "geometry_intake_report": geometry_dir / "geometry_intake_report.json",
    }

    monkeypatch.setattr(MeshBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: mesh_paths))
    monkeypatch.setattr(CasePlannerService, "get_report_paths", classmethod(lambda cls, project_id, case_id: planning_paths))
    monkeypatch.setattr(CasePlannerService, "get_geometry_intake_paths", classmethod(lambda cls, project_id, case_id: geometry_paths))
    monkeypatch.setattr(FoamCaseGeneratorService, "get_report_paths", classmethod(lambda cls, project_id, case_id: planning_paths))
    return mesh_paths, planning_paths, geometry_paths


def seed_mesh(mesh_paths: dict[str, Path], *, case_id: int) -> None:
    mesh_paths["raw_mesh"].write_text("mesh", encoding="utf-8")
    mesh_paths["mesh_report"].write_text(
        json.dumps(
            {
                "summary": {"readiness": {"mesh_ready": True, "warnings": []}},
                "raw_mesh_path": str(mesh_paths["raw_mesh"]),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    mesh_paths["mesh_quality"].write_text(json.dumps({"warnings": []}, indent=2), encoding="utf-8")
    mesh_paths["patch_map"].write_text(
        json.dumps(
            {
                "case_id": case_id,
                "patches": [
                    {"patch_name": "inlet_1", "patch_type": "inlet", "confidence": 0.95},
                    {"patch_name": "outlet_1", "patch_type": "outlet", "confidence": 0.93},
                    {"patch_name": "wall_1", "patch_type": "wall", "confidence": 0.90},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def write_geometry_bundle(
    bundle_dir: Path,
    *,
    case_id: int,
    project_id: int,
    geometry_id: str,
    overrides: dict[str, dict] | None = None,
    skip: set[str] | None = None,
) -> None:
    from services.geometry_intake import (
        BCStrategyArtifact,
        BoundaryConditionMapping,
        BoundaryRole,
        GeometrySemanticTag,
        GeometrySemanticsArtifact,
        InitialFieldDistribution,
        InitialFieldPrior,
        InitialFieldPriorsArtifact,
        MeshRefinementLevel,
        MeshRefinementTarget,
        MeshStrategyArtifact,
        RepairAction,
        RepairActionType,
        RepairPlanArtifact,
        SemanticComponent,
        SemanticSummary,
    )

    overrides = overrides or {}
    skip = skip or set()

    models = {
        "geometry_semantics": GeometrySemanticsArtifact(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            components=[
                SemanticComponent(
                    component_id="inlet-comp",
                    label="inlet",
                    tags=[GeometrySemanticTag.INLET],
                    confidence=0.95,
                    cfd_relevant=True,
                ),
                SemanticComponent(
                    component_id="outlet-comp",
                    label="outlet",
                    tags=[GeometrySemanticTag.OUTLET],
                    confidence=0.92,
                    cfd_relevant=True,
                ),
                SemanticComponent(
                    component_id="blade-comp",
                    label="blade",
                    tags=[GeometrySemanticTag.BLADE],
                    confidence=0.88,
                    cfd_relevant=True,
                ),
                SemanticComponent(
                    component_id="wall-comp",
                    label="wall",
                    tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.DUCT],
                    confidence=0.89,
                    cfd_relevant=True,
                ),
            ],
            summary=SemanticSummary(
                total_components=4,
                cfd_relevant_components=4,
                by_tag={"inlet": 1, "outlet": 1, "blade": 1, "wall": 1, "duct": 1},
            ),
        ),
        "repair_plan": RepairPlanArtifact(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            actions=[
                RepairAction(
                    action_id="repair-1",
                    action_type=RepairActionType.PRESERVE_CLEARANCE,
                    target_component_ids=["blade-comp"],
                    rationale="Preserve blade clearance during stitching.",
                    blocking=True,
                )
            ],
            can_auto_execute=True,
        ),
        "mesh_strategy": MeshStrategyArtifact(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            global_strategy="snappy_with_local_refinement",
            surface_layer_policy="wall_layers_default",
            honor_repair_constraints=True,
            refinement_targets=[
                MeshRefinementTarget(
                    target_id="mesh-target-1",
                    target_component_ids=["blade-comp"],
                    semantic_tags=[GeometrySemanticTag.BLADE],
                    refinement_level=MeshRefinementLevel.EXTRA_FINE,
                    rationale="Resolve blade loading.",
                )
            ],
        ),
        "bc_strategy": BCStrategyArtifact(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            strategy_name="engine_internal_flow_default",
            boundary_conditions=[
                BoundaryConditionMapping(
                    boundary_id="bc-1",
                    boundary_name="inlet_1",
                    boundary_role=BoundaryRole.INLET,
                    target_component_ids=["inlet-comp"],
                    semantic_tags=[GeometrySemanticTag.INLET],
                    condition_type="velocity_inlet",
                    confidence=0.94,
                ),
                BoundaryConditionMapping(
                    boundary_id="bc-2",
                    boundary_name="outlet_1",
                    boundary_role=BoundaryRole.OUTLET,
                    target_component_ids=["outlet-comp"],
                    semantic_tags=[GeometrySemanticTag.OUTLET],
                    condition_type="pressure_outlet",
                    confidence=0.91,
                ),
                BoundaryConditionMapping(
                    boundary_id="bc-3",
                    boundary_name="wall_1",
                    boundary_role=BoundaryRole.WALL,
                    target_component_ids=["blade-comp", "wall-comp"],
                    semantic_tags=[GeometrySemanticTag.BLADE, GeometrySemanticTag.WALL],
                    condition_type="no_slip_wall",
                    confidence=0.90,
                ),
            ],
        ),
        "initial_field_priors": InitialFieldPriorsArtifact(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            priors=[
                InitialFieldPrior(
                    prior_id="prior-u",
                    field_name="U",
                    distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                    region_selector="internalField",
                    semantic_tags=[GeometrySemanticTag.INLET],
                    vector_value=[50.0, 0.0, 0.0],
                    rationale="Initialize flow along the intake axis.",
                ),
                InitialFieldPrior(
                    prior_id="prior-p",
                    field_name="p",
                    distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                    region_selector="internalField",
                    scalar_value=0.0,
                    rationale="Ambient gauge pressure start.",
                ),
            ],
        ),
    }

    for artifact_type, model in models.items():
        if artifact_type in skip:
            continue
        payload = model.model_dump(mode="json")
        payload.update(overrides.get(artifact_type, {}))
        (bundle_dir / f"{artifact_type}.json").write_text(
            json.dumps(payload, indent=2),
            encoding="utf-8",
        )


def test_valid_intake_bundle_enters_planning_path_successfully(client, db_session, meshed_case, step5_paths):
    project, case = meshed_case
    mesh_paths, planning_paths, geometry_paths = step5_paths
    seed_mesh(mesh_paths, case_id=case.id)
    write_geometry_bundle(
        geometry_paths["bundle_dir"],
        case_id=case.id,
        project_id=project.id,
        geometry_id=GEOMETRY_ID,
    )

    response = client.post(
        f"/api/v1/case-generator/cases/{case.id}/plan",
        json={"case_id": case.id, "geometry_bundle_path": str(geometry_paths["bundle_dir"])},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["plan"]["geometry_planning_inputs"]["bc_strategy"]["strategy_name"] == "engine_internal_flow_default"
    assert payload["plan"]["mesh_inputs"]["mesh_strategy"]["global_strategy"] == "snappy_with_local_refinement"
    assert planning_paths["case_plan"].exists()
    assert planning_paths["physics_plan"].exists()
    assert geometry_paths["geometry_intake_report"].exists()

    db_session.refresh(case)
    assert case.status == CaseStatus.PLANNED.value

    generate_response = client.post(f"/api/v1/case-generator/cases/{case.id}/generate", json={"case_id": case.id})
    assert generate_response.status_code == 200

    velocity_file = planning_paths["foam_case_dir"] / "0" / "U"
    assert velocity_file.exists()
    assert "internalField uniform (50.0 0.0 0.0);" in velocity_file.read_text(encoding="utf-8")
    assert planning_paths["case_manifest"].exists()


def test_missing_intake_artifact_blocks_downstream_planning(client, db_session, meshed_case, step5_paths):
    project, case = meshed_case
    mesh_paths, planning_paths, geometry_paths = step5_paths
    seed_mesh(mesh_paths, case_id=case.id)
    write_geometry_bundle(
        geometry_paths["bundle_dir"],
        case_id=case.id,
        project_id=project.id,
        geometry_id=GEOMETRY_ID,
        skip={"bc_strategy"},
    )

    response = client.post(
        f"/api/v1/case-generator/cases/{case.id}/plan",
        json={"case_id": case.id, "geometry_bundle_path": str(geometry_paths["bundle_dir"])},
    )

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["message"] == "Geometry intake blocked downstream planning"
    assert detail["geometry_intake_report"]["can_proceed"] is False
    assert planning_paths["case_plan"].exists() is False
    assert planning_paths["physics_plan"].exists() is False
    assert geometry_paths["geometry_intake_report"].exists()

    db_session.refresh(case)
    assert case.status == CaseStatus.MESHED.value


def test_governance_events_emitted_in_integrated_path(client, db_session, meshed_case, step5_paths):
    project, case = meshed_case
    mesh_paths, _, geometry_paths = step5_paths
    seed_mesh(mesh_paths, case_id=case.id)
    write_geometry_bundle(
        geometry_paths["bundle_dir"],
        case_id=case.id,
        project_id=project.id,
        geometry_id=GEOMETRY_ID,
    )

    response = client.post(
        f"/api/v1/case-generator/cases/{case.id}/plan",
        json={"case_id": case.id, "geometry_bundle_path": str(geometry_paths["bundle_dir"])},
    )

    assert response.status_code == 200
    event_types = [
        event.event_type
        for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).order_by(CaseEvent.id).all()
    ]
    assert EventType.PLANNING_STARTED.value in event_types
    assert EventType.GEOMETRY_INTAKE_STARTED.value in event_types
    assert EventType.GEOMETRY_INTAKE_COMPLETED.value in event_types
    assert EventType.PLANNING_COMPLETED.value in event_types


def test_artifact_persistence_happens_in_integrated_path(client, db_session, meshed_case, step5_paths):
    project, case = meshed_case
    mesh_paths, planning_paths, geometry_paths = step5_paths
    seed_mesh(mesh_paths, case_id=case.id)
    write_geometry_bundle(
        geometry_paths["bundle_dir"],
        case_id=case.id,
        project_id=project.id,
        geometry_id=GEOMETRY_ID,
    )

    response = client.post(
        f"/api/v1/case-generator/cases/{case.id}/plan",
        json={"case_id": case.id, "geometry_bundle_path": str(geometry_paths["bundle_dir"])},
    )

    assert response.status_code == 200

    artifacts = db_session.query(Artifact).filter(Artifact.case_id == case.id).all()
    artifact_types = {artifact.artifact_type for artifact in artifacts}
    assert ArtifactType.GEOMETRY_SEMANTICS.value in artifact_types
    assert ArtifactType.REPAIR_PLAN.value in artifact_types
    assert ArtifactType.MESH_STRATEGY.value in artifact_types
    assert ArtifactType.BC_STRATEGY.value in artifact_types
    assert ArtifactType.INITIAL_FIELD_PRIORS.value in artifact_types
    assert ArtifactType.GEOMETRY_INTAKE_REPORT.value in artifact_types
    assert ArtifactType.CASE_PLAN.value in artifact_types
    assert ArtifactType.PHYSICS_PLAN.value in artifact_types

    assert planning_paths["case_plan"].exists()
    assert planning_paths["physics_plan"].exists()
    assert geometry_paths["geometry_semantics"].exists()
    assert geometry_paths["repair_plan"].exists()
    assert geometry_paths["mesh_strategy"].exists()
    assert geometry_paths["bc_strategy"].exists()
    assert geometry_paths["initial_field_priors"].exists()
    assert geometry_paths["geometry_intake_report"].exists()


def test_generate_path_does_not_duplicate_case_generation_events_or_artifacts(client, db_session, meshed_case, step5_paths):
    project, case = meshed_case
    mesh_paths, planning_paths, geometry_paths = step5_paths
    seed_mesh(mesh_paths, case_id=case.id)
    write_geometry_bundle(
        geometry_paths["bundle_dir"],
        case_id=case.id,
        project_id=project.id,
        geometry_id=GEOMETRY_ID,
    )

    plan_response = client.post(
        f"/api/v1/case-generator/cases/{case.id}/plan",
        json={"case_id": case.id, "geometry_bundle_path": str(geometry_paths["bundle_dir"])},
    )
    assert plan_response.status_code == 200

    generate_response = client.post(f"/api/v1/case-generator/cases/{case.id}/generate", json={"case_id": case.id})
    assert generate_response.status_code == 200

    event_types = [
        event.event_type
        for event in db_session.query(CaseEvent).filter(CaseEvent.case_id == case.id).all()
    ]
    assert event_types.count(EventType.CASE_GEN_STARTED.value) == 1
    assert event_types.count(EventType.CASE_GEN_COMPLETED.value) == 1

    artifact_counts = {}
    for artifact in db_session.query(Artifact).filter(Artifact.case_id == case.id).all():
        artifact_counts[artifact.artifact_type] = artifact_counts.get(artifact.artifact_type, 0) + 1

    assert artifact_counts[ArtifactType.FOAM_CASE.value] == 1
    assert artifact_counts[ArtifactType.BOUNDARY_MAPPING_REPORT.value] == 1
    assert artifact_counts[ArtifactType.SOLVER_READINESS.value] == 1
    assert artifact_counts[ArtifactType.CASE_GENERATION_REPORT.value] == 1
    assert artifact_counts[ArtifactType.CASE_MANIFEST.value] == 1
    assert planning_paths["case_manifest"].exists()
