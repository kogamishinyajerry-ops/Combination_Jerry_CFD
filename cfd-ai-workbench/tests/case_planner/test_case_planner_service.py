"""Tests for Step 5 case planner service."""

from __future__ import annotations

import json

from services.case_planner.service import CasePlannerService


def test_plan_case_placeholder(tmp_path):
    mesh_report = tmp_path / "mesh_report.json"
    mesh_report.write_text(json.dumps({"summary": {"readiness": {"mesh_ready": True, "warnings": []}}}, indent=2), encoding="utf-8")
    patch_map = tmp_path / "patch_map.json"
    patch_map.write_text(json.dumps({"case_id": 1, "patches": [{"patch_name": "inlet_1", "patch_type": "inlet", "confidence": 0.9}]}, indent=2), encoding="utf-8")
    mesh_quality = tmp_path / "mesh_quality.json"
    mesh_quality.write_text(json.dumps({"warnings": []}, indent=2), encoding="utf-8")

    service = CasePlannerService()
    plan = service.plan_case(
        case_id=1,
        mesh_readiness_path=str(mesh_report),
        patch_map_path=str(patch_map),
        mesh_quality_path=str(mesh_quality),
        output_dir=str(tmp_path),
    )

    assert plan.case_id == 1
    assert plan.solver.value == "simpleFoam"
    assert len(plan.boundary_conditions) == 1
    assert plan.planning_advisory.status == "insufficient_context"
    assert plan.planning_advisory.hints == []
