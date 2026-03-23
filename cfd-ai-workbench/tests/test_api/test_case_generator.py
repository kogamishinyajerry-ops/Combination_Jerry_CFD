"""Tests for Step 5 case generator API endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from core.domain.enums import CaseStatus
from core.domain.models import Case, Project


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
    case = Case(project_id=project.id, name="Case Gen Case", status=CaseStatus.MESHED.value)
    db_session.add(case)
    db_session.commit()
    return project, case


@pytest.fixture
def step5_paths(tmp_path, monkeypatch):
    from services.mesh_builder.service import MeshBuilderService
    from services.case_planner.service import CasePlannerService
    from services.foam_case_generator.service import FoamCaseGeneratorService

    mesh_dir = tmp_path / "mesh"
    step5_dir = tmp_path / "case_generation"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    step5_dir.mkdir(parents=True, exist_ok=True)

    mesh_paths = {
        "mesh_report": mesh_dir / "mesh_report.json",
        "mesh_quality": mesh_dir / "mesh_quality.json",
        "patch_map": mesh_dir / "patch_map.json",
        "mesh_build_log": mesh_dir / "mesh_build_log.json",
        "raw_mesh": mesh_dir / "mesh_1.msh",
    }
    step5_paths = {
        "case_plan": step5_dir / "case_plan.json",
        "boundary_mapping_report": step5_dir / "boundary_mapping_report.json",
        "solver_readiness": step5_dir / "solver_readiness.json",
        "case_generation_report": step5_dir / "case_generation_report.json",
        "foam_case_dir": step5_dir / "openfoam_case",
    }

    monkeypatch.setattr(MeshBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: mesh_paths))
    monkeypatch.setattr(CasePlannerService, "get_report_paths", classmethod(lambda cls, project_id, case_id: step5_paths))
    monkeypatch.setattr(FoamCaseGeneratorService, "get_report_paths", classmethod(lambda cls, project_id, case_id: step5_paths))
    return mesh_paths, step5_paths


def seed_mesh(mesh_paths):
    mesh_paths["raw_mesh"].write_text("mesh", encoding="utf-8")
    mesh_paths["mesh_report"].write_text(json.dumps({"summary": {"readiness": {"mesh_ready": True, "warnings": []}}, "raw_mesh_path": str(mesh_paths["raw_mesh"])}, indent=2), encoding="utf-8")
    mesh_paths["mesh_quality"].write_text(json.dumps({"warnings": []}, indent=2), encoding="utf-8")
    mesh_paths["patch_map"].write_text(json.dumps({"case_id": 1, "patches": [{"patch_name": "inlet_1", "patch_type": "inlet", "confidence": 0.9}]}, indent=2), encoding="utf-8")


def test_create_case_plan_success(client, meshed_case, step5_paths):
    _, case = meshed_case
    mesh_paths, step5 = step5_paths
    seed_mesh(mesh_paths)

    response = client.post(f"/api/v1/case-generator/cases/{case.id}/plan", json={"case_id": case.id})
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert step5["case_plan"].exists()


def test_generate_case_success(client, meshed_case, step5_paths):
    _, case = meshed_case
    mesh_paths, step5 = step5_paths
    seed_mesh(mesh_paths)
    plan_response = client.post(f"/api/v1/case-generator/cases/{case.id}/plan", json={"case_id": case.id})
    assert plan_response.status_code == 200

    response = client.post(f"/api/v1/case-generator/cases/{case.id}/generate", json={"case_id": case.id})
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert step5["case_generation_report"].exists()
    assert step5["solver_readiness"].exists()

    report_response = client.get(f"/api/v1/case-generator/cases/{case.id}/report")
    assert report_response.status_code == 200

    readiness_response = client.get(f"/api/v1/case-generator/cases/{case.id}/solver-readiness")
    assert readiness_response.status_code == 200
    assert readiness_response.json()["exists"] is True

    mapping_response = client.get(f"/api/v1/case-generator/cases/{case.id}/boundary-mapping")
    assert mapping_response.status_code == 200
