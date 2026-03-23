"""Tests for Step 5 foam case generator service."""

from __future__ import annotations

import json
from datetime import datetime

from services.case_planner.schemas import BCType, BoundaryConditionSpec, BoundaryRole, CasePlan, CaseType, FieldType, NumericalSettings, PhysicalProperties, RuntimeSettings, SolverType, TemporalMode, TurbulenceModel
from services.foam_case_generator.service import FoamCaseGeneratorService


def test_generate_case_placeholder(tmp_path):
    case_plan = CasePlan(
        case_id=1,
        case_type=CaseType.EXTERNAL_FLOW_STEADY,
        solver=SolverType.SIMPLE_FOAM,
        temporal_mode=TemporalMode.STEADY,
        turbulence_model=TurbulenceModel.K_EPSILON,
        physical_properties=PhysicalProperties(),
        boundary_conditions=[
            BoundaryConditionSpec(
                patch_name="inlet_1",
                role=BoundaryRole.INLET,
                field_name=FieldType.U,
                bc_type=BCType.FIXED_VALUE,
                value=10.0,
            )
        ],
        numerical_settings=NumericalSettings(),
        runtime_settings=RuntimeSettings(),
        metadata={},
    )
    case_plan_path = tmp_path / "case_plan.json"
    case_plan_path.write_text(case_plan.model_dump_json(indent=2), encoding="utf-8")

    mesh_report = tmp_path / "mesh_report.json"
    raw_mesh = tmp_path / "mesh_1.msh"
    raw_mesh.write_text("mesh", encoding="utf-8")
    mesh_report.write_text(json.dumps({"summary": {"readiness": {"mesh_ready": True, "warnings": []}}, "raw_mesh_path": str(raw_mesh)}, indent=2), encoding="utf-8")
    patch_map = tmp_path / "patch_map.json"
    patch_map.write_text(json.dumps({"case_id": 1, "patches": [{"patch_name": "inlet_1", "patch_type": "inlet", "confidence": 0.9}]}, indent=2), encoding="utf-8")

    result = FoamCaseGeneratorService().generate_case(
        case_plan_path=str(case_plan_path),
        mesh_readiness_path=str(mesh_report),
        patch_map_path=str(patch_map),
        output_dir=str(tmp_path / "out"),
    )

    assert result.case_id == 1
    assert result.status.value == "success"
    assert (tmp_path / "out" / "case_1" / "0" / "U").exists()
