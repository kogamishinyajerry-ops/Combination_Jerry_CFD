"""Unit tests for report persistence helpers in CAD quality gate."""

from pathlib import Path

from core.domain.models import Artifact, Case, Project
from services.cad_quality_gate.service import CadQualityGateService
from services.cad_quality_gate.schemas import (
    IssueSeverity,
    IssueType,
    QualityIssue,
    QualityReport,
    QualitySummary,
)


def build_report(case_id: int) -> QualityReport:
    issue = QualityIssue(
        issue_id="issue-1",
        issue_type=IssueType.OPEN_EDGE,
        severity=IssueSeverity.ERROR,
        message="Open edge detected",
        detector_name="open_edges_detector",
    )
    return QualityReport(
        case_id=case_id,
        input_file_name="fixture.step",
        detectors_run=["open_edges_detector"],
        detector_results={},
        summary=QualitySummary(
            total_issues=1,
            error_count=1,
            readiness=False,
            blocking_reasons=["Open edges present"],
            issues_by_type={"open_edge": 1},
        ),
        issues=[issue],
        gate_passed=False,
        gate_decision_reason="Geometry not ready",
    )


def test_save_report_persists_quality_json_files(db_session, monkeypatch, tmp_path):
    project = Project(name="QG Project")
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(project_id=project.id, name="QG Case", status="uploaded")
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    cad_dir = tmp_path / "cad"
    paths = {
        "quality_report": cad_dir / "quality_report.json",
        "issues": cad_dir / "issues.json",
        "topology_refs": cad_dir / "topology_refs.json",
        "detector_results": cad_dir / "detector_results.json",
    }
    monkeypatch.setattr(
        CadQualityGateService,
        "get_report_paths",
        classmethod(lambda cls, project_id, case_id: paths),
    )

    service = CadQualityGateService(db_session)
    report = build_report(case.id)
    service._save_report(case, report)
    db_session.commit()

    assert paths["quality_report"].exists()
    assert paths["issues"].exists()
    assert paths["topology_refs"].exists()

    reloaded = CadQualityGateService.load_report(project.id, case.id)
    issues = CadQualityGateService.load_issues(project.id, case.id)
    assert reloaded.case_id == case.id
    assert issues[0]["issue_type"] == "open_edge"

    artifact = db_session.query(Artifact).filter(Artifact.case_id == case.id).one()
    assert artifact.relative_path == "cad/quality_report.json"
    assert artifact.metadata_json["issues_path"] == "cad/issues.json"
