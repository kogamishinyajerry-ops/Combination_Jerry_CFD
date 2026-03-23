"""Tests for Step 4 mesh API endpoints."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from core.domain.enums import CaseStatus
from core.domain.models import Case, Project
from services.domain_builder.schemas import BoundaryCandidate, BoundaryCandidateType, DomainBuildMode, DomainReport, DomainSummary, RegionMap


@pytest.fixture
def client(db_session):
    from core.storage.database import get_db

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def domain_ready_case(db_session):
    project = Project(name="Mesh Project", description="For mesh tests")
    db_session.add(project)
    db_session.flush()

    case = Case(
        project_id=project.id,
        name="Mesh Case",
        status=CaseStatus.DOMAIN_READY.value,
        input_file_name="test.step",
        input_file_path="input.step",
        workspace_path="case_workspace",
    )
    db_session.add(case)
    db_session.commit()
    return project, case


@pytest.fixture
def mesh_paths(tmp_path, monkeypatch):
    from services.domain_builder.service import DomainBuilderService
    from services.mesh_builder.service import MeshBuilderService

    domain_dir = tmp_path / "domain"
    mesh_dir = tmp_path / "mesh"
    domain_dir.mkdir(parents=True, exist_ok=True)
    mesh_dir.mkdir(parents=True, exist_ok=True)

    domain_paths = {
        "domain_report": domain_dir / "domain_report.json",
        "boundary_candidates": domain_dir / "boundary_candidates.json",
        "region_map": domain_dir / "region_map.json",
        "domain_geometry": domain_dir / "domain_1.step",
    }
    mesh_paths = {
        "mesh_report": mesh_dir / "mesh_report.json",
        "mesh_quality": mesh_dir / "mesh_quality.json",
        "patch_map": mesh_dir / "patch_map.json",
        "mesh_build_log": mesh_dir / "mesh_build_log.json",
        "raw_mesh": mesh_dir / "mesh_1.msh",
    }

    monkeypatch.setattr(DomainBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: domain_paths))
    monkeypatch.setattr(MeshBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: mesh_paths))
    return domain_paths, mesh_paths


def seed_domain_artifacts(case_id: int, domain_paths: dict[str, Path]) -> None:
    domain_paths["domain_geometry"].write_text("domain geometry", encoding="utf-8")
    boundaries = [
        BoundaryCandidate(
            candidate_id="inlet_1",
            candidate_type=BoundaryCandidateType.INLET_CANDIDATE,
            source_entity_refs=["face:1"],
            confidence=0.9,
            description="Inlet",
        ).model_dump(mode="json")
    ]
    domain_paths["boundary_candidates"].write_text(json.dumps(boundaries, indent=2), encoding="utf-8")
    domain_paths["region_map"].write_text(RegionMap().model_dump_json(indent=2), encoding="utf-8")
    domain_report = DomainReport(
        case_id=case_id,
        build_mode=DomainBuildMode.EXTERNAL_FLOW,
        started_at=datetime.now(),
        finished_at=datetime.now(),
        summary=DomainSummary(
            build_mode=DomainBuildMode.EXTERNAL_FLOW,
            success=True,
            boundary_candidate_count=1,
            region_count=1,
        ),
        boundary_candidates=[BoundaryCandidate.model_validate(boundaries[0])],
        region_map=RegionMap(),
        output_domain_geometry_path=str(domain_paths["domain_geometry"]),
    )
    domain_paths["domain_report"].write_text(domain_report.model_dump_json(indent=2), encoding="utf-8")


def test_list_mesh_modes(client):
    response = client.get("/api/v1/mesh/modes")
    assert response.status_code == 200
    modes = [item["mode"] for item in response.json()["modes"]]
    assert "gmsh" in modes
    assert "snappy_fallback" in modes


def test_build_mesh_case_not_found(client):
    response = client.post("/api/v1/mesh/cases/999/build", json={"build_mode": "gmsh", "config": None})
    assert response.status_code == 404


def test_build_mesh_invalid_state(client, db_session):
    project = Project(name="Bad Mesh Project")
    db_session.add(project)
    db_session.flush()
    case = Case(project_id=project.id, name="Bad Mesh Case", status=CaseStatus.UPLOADED.value)
    db_session.add(case)
    db_session.commit()

    response = client.post(f"/api/v1/mesh/cases/{case.id}/build", json={"build_mode": "gmsh", "config": None})
    assert response.status_code == 400


def test_build_mesh_success(client, domain_ready_case, mesh_paths):
    project, case = domain_ready_case
    domain_paths, _ = mesh_paths
    seed_domain_artifacts(case.id, domain_paths)

    response = client.post(f"/api/v1/mesh/cases/{case.id}/build", json={"build_mode": "gmsh", "config": None})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["report"]["summary"]["success"] is True

    report_response = client.get(f"/api/v1/mesh/cases/{case.id}/report")
    assert report_response.status_code == 200

    quality_response = client.get(f"/api/v1/mesh/cases/{case.id}/quality")
    assert quality_response.status_code == 200
    assert quality_response.json()["is_ready"] is True

    patch_response = client.get(f"/api/v1/mesh/cases/{case.id}/patch-map")
    assert patch_response.status_code == 200
    assert patch_response.json()["exists"] is True
