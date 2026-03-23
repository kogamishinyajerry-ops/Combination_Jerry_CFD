"""Quality API tests for Step 2 wiring."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from core.domain.enums import ArtifactType
from core.domain.models import Artifact, Case
from core.storage.database import configure_db, get_db_sync, init_db
from services.cad_quality_gate.schemas import (
    QualityIssue,
    QualityReport,
    QualitySummary,
    IssueSeverity,
    IssueType,
)


@pytest.fixture
def client(tmp_path):
    db_path = tmp_path / "test.db"
    configure_db(db_path)
    init_db(db_path)
    return TestClient(app)


@pytest.fixture
def sample_case(client):
    project = client.post("/api/v1/projects", json={"name": "Quality Project"}).json()
    case = client.post(
        "/api/v1/cases",
        json={
            "name": "Quality Case",
            "project_id": project["id"],
            "simulation_type": "external_flow",
        },
    ).json()

    db = get_db_sync()
    try:
        case_row = db.query(Case).filter_by(id=case["id"]).first()
        case_row.input_file_name = "fixture.step"
        case_row.input_file_path = str(tmp_path_for_case(case["id"]) / "fixture.step")
        Path(case_row.input_file_path).parent.mkdir(parents=True, exist_ok=True)
        Path(case_row.input_file_path).write_text("solid fixture", encoding="utf-8")
        db.commit()
    finally:
        db.close()

    case["input_file_path"] = str(tmp_path_for_case(case["id"]) / "fixture.step")
    return project, case


def tmp_path_for_case(case_id: int) -> Path:
    return Path.cwd() / "workspace" / "test_quality" / f"case_{case_id:06d}"


def build_report(case_id: int) -> QualityReport:
    issue = QualityIssue(
        issue_id="issue-1",
        issue_type=IssueType.OPEN_EDGE,
        severity=IssueSeverity.ERROR,
        message="Open edge detected",
        recommendation="Repair the boundary",
        detector_name="open_edges_detector",
        metrics={"edge_count": 2},
    )
    summary = QualitySummary(
        total_issues=1,
        warning_count=0,
        error_count=1,
        fatal_count=0,
        readiness=False,
        blocking_reasons=["Open edges present"],
        issues_by_type={"open_edge": 1},
        geometry_stats={"face_count": 12},
    )
    return QualityReport(
        case_id=case_id,
        input_file_name="fixture.step",
        detectors_run=["open_edges_detector", "fluid_domain_gate"],
        detector_results={},
        summary=summary,
        issues=[issue],
        gate_passed=False,
        gate_decision_reason="Geometry not ready: Open edges present",
    )


def test_run_quality_check_route_can_be_mocked(client, sample_case, monkeypatch):
    _, case = sample_case
    report = build_report(case["id"])

    def fake_run(self, case_id: int):
        assert case_id == case["id"]
        return report

    monkeypatch.setattr("services.cad_quality_gate.service.CadQualityGateService.run_quality_check", fake_run)

    response = client.post(f"/api/v1/quality/cases/{case['id']}/check")
    assert response.status_code == 200
    data = response.json()
    assert data["case_id"] == case["id"]
    assert data["gate_passed"] is False


def test_quality_report_summary_and_issues_endpoints(client, sample_case, monkeypatch):
    _, case = sample_case
    report = build_report(case["id"])
    base_dir = Path.cwd() / "workspace" / "test_quality_api" / f"case_{case['id']:06d}"
    base_dir.mkdir(parents=True, exist_ok=True)

    report_path = base_dir / "quality_report.json"
    issues_path = base_dir / "issues.json"
    topology_refs_path = base_dir / "topology_refs.json"
    detector_results_path = base_dir / "detector_results.json"

    report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    issues_path.write_text(
        json.dumps([issue.model_dump(mode="json") for issue in report.issues], indent=2),
        encoding="utf-8",
    )
    topology_refs_path.write_text("[]", encoding="utf-8")
    detector_results_path.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        "services.cad_quality_gate.service.CadQualityGateService.get_report_paths",
        classmethod(
            lambda cls, project_id, case_id: {
                "quality_report": report_path,
                "issues": issues_path,
                "topology_refs": topology_refs_path,
                "detector_results": detector_results_path,
            }
        ),
    )

    db = get_db_sync()
    try:
        artifact = Artifact(
            case_id=case["id"],
            artifact_type=ArtifactType.QUALITY_REPORT.value,
            relative_path="cad/quality_report.json",
            metadata_json={
                "total_issues": 1,
                "issue_count": 1,
                "readiness": False,
                "gate_passed": False,
                "issues_path": "cad/issues.json",
                "topology_refs_path": "cad/topology_refs.json",
            },
        )
        db.add(artifact)
        db.commit()
    finally:
        db.close()

    summary = client.get(f"/api/v1/quality/cases/{case['id']}/report/summary")
    assert summary.status_code == 200
    summary_data = summary.json()
    assert summary_data["has_report"] is True
    assert summary_data["issue_count"] == 1
    assert summary_data["readiness"] is False

    issues = client.get(f"/api/v1/quality/cases/{case['id']}/report/issues")
    assert issues.status_code == 200
    issues_data = issues.json()
    assert issues_data["total"] == 1
    assert issues_data["issues"][0]["issue_type"] == "open_edge"

    report_response = client.get(f"/api/v1/quality/cases/{case['id']}/report")
    assert report_response.status_code == 200
    assert report_response.json()["summary"]["total_issues"] == 1
