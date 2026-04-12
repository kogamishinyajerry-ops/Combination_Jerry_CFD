"""Persistence tests for Step 5 artifacts."""

from __future__ import annotations

from datetime import datetime

from services.case_planner.schemas import BCType, BoundaryConditionSpec, BoundaryRole, CasePlan, CaseType, FieldType, NumericalSettings, PhysicalProperties, RuntimeSettings, SolverType, TemporalMode, TurbulenceModel
from services.case_planner.service import CasePlannerService
from services.case_planner.schemas import CaseGenerationReport, CaseGenerationSummary, WriterRecord
from services.foam_case_generator.service import FoamCaseGeneratorService


def test_case_plan_roundtrip(tmp_path, monkeypatch):
    plan = CasePlan(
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
    )
    paths = {
        "case_plan": tmp_path / "case_plan.json",
        "case_manifest": tmp_path / "case_manifest.json",
        "boundary_mapping_report": tmp_path / "boundary_mapping_report.json",
        "solver_readiness": tmp_path / "solver_readiness.json",
        "case_generation_report": tmp_path / "case_generation_report.json",
        "foam_case_dir": tmp_path / "openfoam_case",
    }
    monkeypatch.setattr(CasePlannerService, "get_report_paths", classmethod(lambda cls, project_id, case_id: paths))
    paths["case_plan"].write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    loaded = CasePlannerService.load_plan(1, 1)
    assert loaded.case_id == 1
    assert loaded.solver.value == "simpleFoam"


def test_case_generation_report_roundtrip(tmp_path, monkeypatch):
    report = CaseGenerationReport(
        case_id=1,
        started_at=datetime.now(),
        finished_at=datetime.now(),
        duration_seconds=1.0,
        case_plan_path="case_plan.json",
        generated_case_path="openfoam_case",
        summary=CaseGenerationSummary(success=True, files_generated=["0/U"], solver_readiness_result=True),
        boundary_mapping_report_path="boundary_mapping_report.json",
        solver_readiness_path="solver_readiness.json",
        writer_records=[WriterRecord(writer_name="zero", file_written="0/U", success=True, message="ok")],
    )
    paths = {
        "case_plan": tmp_path / "case_plan.json",
        "case_manifest": tmp_path / "case_manifest.json",
        "boundary_mapping_report": tmp_path / "boundary_mapping_report.json",
        "solver_readiness": tmp_path / "solver_readiness.json",
        "case_generation_report": tmp_path / "case_generation_report.json",
        "foam_case_dir": tmp_path / "openfoam_case",
    }
    monkeypatch.setattr(FoamCaseGeneratorService, "get_report_paths", classmethod(lambda cls, project_id, case_id: paths))
    paths["case_generation_report"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    loaded = FoamCaseGeneratorService.load_generation_report(1, 1)
    assert loaded.case_id == 1
    assert loaded.summary.success is True
