"""Persistence tests for Step 4 mesh artifacts."""

from __future__ import annotations

from datetime import datetime

from services.mesh_builder.service import MeshBuilderService
from services.mesh_builder.schemas import MeshBuildMode, MeshBuildRecord, MeshConfig, MeshQualityMetrics, MeshReadiness, MeshReport, MeshStatus, MeshSummary


def test_mesh_report_roundtrip(tmp_path, monkeypatch):
    report = MeshReport(
        case_id=1,
        build_mode=MeshBuildMode.GMSH,
        started_at=datetime.now(),
        finished_at=datetime.now(),
        duration_seconds=1.0,
        config=MeshConfig(build_mode=MeshBuildMode.GMSH),
        build_record=MeshBuildRecord(
            builder_name="gmsh",
            success=True,
            message="ok",
            started_at=datetime.now(),
            finished_at=datetime.now(),
            duration_seconds=1.0,
        ),
        summary=MeshSummary(
            build_mode=MeshBuildMode.GMSH,
            success=True,
            status=MeshStatus.SUCCESS,
            patch_count=1,
            element_count=100,
            quality_gate_result=True,
            readiness=MeshReadiness(
                mesh_ready=True,
                blocking_reasons=[],
                warnings=[],
                recommended_next_step="proceed_to_step5",
                quality_gate_passed=True,
                patch_map_complete=True,
            ),
        ),
        quality_metrics=MeshQualityMetrics(
            node_count=10,
            element_count=100,
            invalid_element_count=0,
            min_quality=0.8,
            max_quality=0.95,
            avg_quality=0.9,
            boundary_group_count=1,
            volume_region_count=1,
            warnings=[],
            notes=[],
        ),
        patch_map_path="patch_map.json",
        raw_mesh_path="mesh.msh",
        build_log_path="mesh_build_log.json",
    )
    paths = {
        "mesh_report": tmp_path / "mesh_report.json",
        "mesh_quality": tmp_path / "mesh_quality.json",
        "patch_map": tmp_path / "patch_map.json",
        "mesh_build_log": tmp_path / "mesh_build_log.json",
        "raw_mesh": tmp_path / "mesh_1.msh",
    }
    monkeypatch.setattr(MeshBuilderService, "get_report_paths", classmethod(lambda cls, project_id, case_id: paths))
    paths["mesh_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    loaded = MeshBuilderService.load_report(1, 1)
    assert loaded.case_id == 1
    assert loaded.summary.readiness.mesh_ready is True
