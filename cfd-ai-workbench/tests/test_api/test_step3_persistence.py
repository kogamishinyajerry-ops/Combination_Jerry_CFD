"""Persistence tests for Step 3 healing/domain artifacts."""

from datetime import datetime
import json

from core.domain.models import Case, Project
from services.domain_builder.service import DomainBuilderService
from services.domain_builder.schemas import DomainBuildMode, DomainReport, DomainSummary, RegionMap
from services.geometry_healer.service import GeometryHealerService
from services.geometry_healer.schemas import GeometryStability, HealingReport, HealingSummary


def test_healing_report_roundtrip(tmp_path, monkeypatch):
    report = HealingReport(
        case_id=1,
        source_geometry="input.step",
        started_at=datetime.now(),
        finished_at=datetime.now(),
        actions=[],
        summary=HealingSummary(
            actions_run=1,
            success_count=1,
            failed_count=0,
            geometry_stability=GeometryStability.STABLE,
            residual_readiness=True,
            blocking_failures=[],
            issues_resolved=1,
            issues_remaining=0,
        ),
        output_geometry_path="healed.step",
    )
    paths = {
        "healing_report": tmp_path / "healing_report.json",
        "residual_report": tmp_path / "residual_issue_report.json",
        "healed_geometry": tmp_path / "healed_1.step",
    }
    monkeypatch.setattr(GeometryHealerService, "get_report_paths", classmethod(lambda cls, project_id, case_id: paths))
    paths["healing_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    loaded = GeometryHealerService.load_report(1, 1)
    assert loaded.case_id == 1
    assert loaded.summary.residual_readiness is True


def test_domain_report_roundtrip(tmp_path, monkeypatch):
    report = DomainReport(
        case_id=1,
        build_mode=DomainBuildMode.EXTERNAL_FLOW,
        started_at=datetime.now(),
        finished_at=datetime.now(),
        summary=DomainSummary(
            build_mode=DomainBuildMode.EXTERNAL_FLOW,
            success=True,
            boundary_candidate_count=0,
            region_count=0,
        ),
        boundary_candidates=[],
        region_map=RegionMap(),
        output_domain_geometry_path="domain.step",
    )
    paths = {
        "domain_report": tmp_path / "domain_report.json",
        "boundary_candidates": tmp_path / "boundary_candidates.json",
        "region_map": tmp_path / "region_map.json",
        "domain_geometry": tmp_path / "domain_1.step",
    }
    monkeypatch.setattr(DomainBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: paths))
    paths["domain_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    loaded = DomainBuilderService.load_report(1, 1)
    assert loaded.case_id == 1
    assert loaded.summary.success is True
