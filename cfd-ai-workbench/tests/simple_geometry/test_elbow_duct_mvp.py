"""Targeted tests for the elbow-duct simple-geometry MVP path."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters.openfoam.docker_client import DockerExecutionResult
from core.domain.enums import CaseStatus
from core.domain.models import Case, Project
from core.storage.paths import PathManager
import core.storage.paths as paths_module
from services.case_planner import CasePlannerService
from services.case_planner.schemas import CaseType
from services.foam_case_generator import FoamCaseGeneratorService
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
from services.numerics_validation.service import NumericsValidationService
from services.runner.monitor import RuntimeMonitor
from services.simple_geometry import ElbowDuctMVPService


class ElbowDuctBundleFixtureBuilder:
    """Builds an elbow-duct geometry bundle aligned to the MVP contract."""

    CASE_ID = 7002
    PROJECT_ID = 7002
    GEOMETRY_ID = "elbow-duct-mvp"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "elbow_duct",
            "inlet_leg_length_m": 0.6,
            "outlet_leg_length_m": 0.6,
            "duct_width_m": 0.1,
            "inlet_flow_axis": "x",
            "outlet_flow_axis": "y",
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "l_shaped_rectangular_proxy",
                "inlet_leg_cells": 24,
                "bend_cells": 8,
                "outlet_leg_cells": 24,
                "transverse_cells": 6,
            },
            "runtime_hints": {
                "flow_regime": "internal_flow",
                "turbulence_model_hint": "laminar",
                "fluid_name": "air",
                "outlet_pressure_pa": 0.0,
            },
        }

    @classmethod
    def build_bundle_models(cls) -> dict[str, object]:
        metadata = {
            "simple_geometry": cls._simple_geometry_metadata(),
            "schema_version": "geometry-intelligence/v1",
        }
        return {
            "geometry_semantics": GeometrySemanticsArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                primary_flow_axis="x",
                metadata=metadata,
                components=[
                    SemanticComponent(
                        component_id="elbow-duct-inlet",
                        label="inlet",
                        tags=[GeometrySemanticTag.INLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=36,
                        centroid=[0.0, 0.05, 0.0],
                    ),
                    SemanticComponent(
                        component_id="elbow-duct-outlet",
                        label="outlet",
                        tags=[GeometrySemanticTag.OUTLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=36,
                        centroid=[0.65, 0.7, 0.0],
                    ),
                    SemanticComponent(
                        component_id="elbow-duct-wall",
                        label="walls",
                        tags=[GeometrySemanticTag.WALL],
                        confidence=0.98,
                        cfd_relevant=True,
                        face_count=224,
                        centroid=[0.6, 0.05, 0.05],
                    ),
                    SemanticComponent(
                        component_id="elbow-duct-bend",
                        label="elbow_duct_core",
                        tags=[GeometrySemanticTag.DUCT],
                        confidence=0.97,
                        cfd_relevant=True,
                        face_count=48,
                        centroid=[0.65, 0.05, 0.0],
                    ),
                ],
                summary=SemanticSummary(
                    total_components=4,
                    cfd_relevant_components=4,
                    by_tag={"inlet": 1, "outlet": 1, "wall": 1, "duct": 1},
                ),
            ),
            "repair_plan": RepairPlanArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                actions=[
                    RepairAction(
                        action_id="seal-elbow-duct-openings",
                        action_type=RepairActionType.SEAL_BOUNDARY,
                        target_component_ids=["elbow-duct-inlet", "elbow-duct-outlet"],
                        rationale="Preserve explicit inlet and outlet openings for the runtime harness.",
                    ),
                    RepairAction(
                        action_id="preserve-elbow-bend-continuity",
                        action_type=RepairActionType.STITCH_GAP,
                        target_component_ids=["elbow-duct-wall", "elbow-duct-bend"],
                        rationale="Keep the bend region continuous for the structured MVP runtime path.",
                    ),
                ],
                can_auto_execute=True,
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="elbow_duct_blockmesh_v1",
                surface_layer_policy="minimal_wall_layers_for_mvp",
                refinement_targets=[
                    MeshRefinementTarget(
                        target_id="elbow-duct-bend-refinement",
                        target_component_ids=["elbow-duct-bend"],
                        semantic_tags=[GeometrySemanticTag.DUCT],
                        refinement_level=MeshRefinementLevel.FINE,
                        rationale="Use slightly finer resolution through the bend region for the elbow MVP.",
                    ),
                    MeshRefinementTarget(
                        target_id="elbow-duct-wall-refinement",
                        target_component_ids=["elbow-duct-wall"],
                        semantic_tags=[GeometrySemanticTag.WALL],
                        refinement_level=MeshRefinementLevel.MEDIUM,
                        rationale="Keep wall resolution moderate for deterministic runtime.",
                    ),
                ],
                assumptions=["Structured blockMesh generation is expected downstream."],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="elbow_duct_internal_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="elbow-duct-inlet-bc",
                        boundary_name="inlet",
                        boundary_role=BoundaryRole.INLET,
                        target_component_ids=["elbow-duct-inlet"],
                        semantic_tags=[GeometrySemanticTag.INLET],
                        condition_type="velocity_inlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="elbow-duct-outlet-bc",
                        boundary_name="outlet",
                        boundary_role=BoundaryRole.OUTLET,
                        target_component_ids=["elbow-duct-outlet"],
                        semantic_tags=[GeometrySemanticTag.OUTLET],
                        condition_type="pressure_outlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="elbow-duct-wall-bc",
                        boundary_name="walls",
                        boundary_role=BoundaryRole.WALL,
                        target_component_ids=["elbow-duct-wall"],
                        semantic_tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.DUCT],
                        condition_type="no_slip_wall",
                        confidence=0.98,
                    ),
                ],
                unresolved_components=[],
            ),
            "initial_field_priors": InitialFieldPriorsArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                priors=[
                    InitialFieldPrior(
                        prior_id="elbow-duct-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.INLET, GeometrySemanticTag.DUCT],
                        vector_value=[0.2, 0.0, 0.0],
                        rationale="Initialize the elbow-duct inlet-aligned core flow directly from the bundle.",
                    ),
                    InitialFieldPrior(
                        prior_id="elbow-duct-p",
                        field_name="p",
                        distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.OUTLET],
                        scalar_value=0.0,
                        rationale="Use outlet gauge pressure as the initial reference field.",
                    ),
                ],
                assumptions=["Internal-field priors should pass straight into case generation."],
            ),
        }

    @classmethod
    def write_bundle(cls, bundle_dir: Path) -> None:
        bundle_dir.mkdir(parents=True, exist_ok=True)
        for artifact_type, model in cls.build_bundle_models().items():
            (bundle_dir / f"{artifact_type}.json").write_text(
                model.model_dump_json(indent=2),
                encoding="utf-8",
            )


def _configure_path_manager(tmp_path: Path) -> None:
    paths_module._path_manager = PathManager(tmp_path)


def _create_case(db_session) -> Case:
    project = Project(
        id=ElbowDuctBundleFixtureBuilder.PROJECT_ID,
        name="Elbow Duct MVP Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=ElbowDuctBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Elbow Duct MVP Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": ElbowDuctBundleFixtureBuilder.GEOMETRY_ID},
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)
    return case


def _write_runtime_inputs(tmp_path: Path) -> tuple[Path, Path]:
    patch_map_path = tmp_path / "patch_map.json"
    mesh_readiness_path = tmp_path / "mesh_readiness.json"
    patch_map_path.write_text(
        json.dumps(
            {
                "case_id": ElbowDuctBundleFixtureBuilder.CASE_ID,
                "patches": [
                    {"patch_name": "inlet", "patch_type": "inlet", "confidence": 0.99},
                    {"patch_name": "outlet", "patch_type": "outlet", "confidence": 0.99},
                    {"patch_name": "walls", "patch_type": "wall", "confidence": 0.98},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    mesh_readiness_path.write_text(
        json.dumps({"summary": {"readiness": {"mesh_ready": True, "warnings": []}}}, indent=2),
        encoding="utf-8",
    )
    return mesh_readiness_path, patch_map_path


def test_elbow_duct_intake_planning_compatibility(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    ElbowDuctBundleFixtureBuilder.write_bundle(bundle_dir)
    mesh_readiness_path, patch_map_path = _write_runtime_inputs(tmp_path)
    case = _create_case(db_session)

    plan = CasePlannerService().plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(mesh_readiness_path),
        patch_map_path=str(patch_map_path),
        geometry_bundle_path=str(bundle_dir),
        user_overrides={
            "turbulence_model": "laminar",
            "inlet_velocity": 0.2,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 2000.0,
                "write_interval": 400.0,
                "end_condition": "steadyState",
            },
            "numerical_settings": {
                "div_schemes_profile": "upwind",
                "grad_schemes_profile": "Gauss linear",
                "laplacian_profile": "Gauss linear corrected",
                "solver_tolerances": {
                    "p": 1.0e-07,
                    "U": 1.0e-07,
                    "k": 1.0e-07,
                    "epsilon": 1.0e-07,
                },
                "relaxation_factors": {
                    "p": 0.2,
                    "U": 0.4,
                    "k": 0.4,
                    "epsilon": 0.4,
                },
                "max_iterations": 2000,
                "notes": "Conservative numerics profile for elbow-duct MVP stabilization.",
            },
        },
    )

    assert plan.case_type == CaseType.INTERNAL_FLOW_STEADY
    assert [boundary.patch_name for boundary in plan.boundary_conditions] == ["inlet", "outlet", "walls"]
    assert plan.mesh_inputs["mesh_strategy"]["global_strategy"] == "elbow_duct_blockmesh_v1"
    assert plan.runtime_settings.end_time == pytest.approx(2000.0)
    assert plan.runtime_settings.write_interval == pytest.approx(400.0)
    assert plan.numerical_settings.div_schemes_profile == "upwind"
    assert plan.numerical_settings.relaxation_factors["U"] == pytest.approx(0.4)
    assert plan.geometry_planning_inputs is not None
    assert any(
        GeometrySemanticTag.DUCT in component.tags
        for component in plan.geometry_planning_inputs.geometry_semantics.components
    )
    assert plan.geometry_planning_inputs.initial_field_priors.priors[0].region_selector == "internalField"


def test_elbow_duct_case_generation_outputs(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    ElbowDuctBundleFixtureBuilder.write_bundle(bundle_dir)
    mesh_readiness_path, patch_map_path = _write_runtime_inputs(tmp_path)
    case = _create_case(db_session)

    planner = CasePlannerService()
    planner.plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(mesh_readiness_path),
        patch_map_path=str(patch_map_path),
        geometry_bundle_path=str(bundle_dir),
        user_overrides={
            "turbulence_model": "laminar",
            "inlet_velocity": 0.2,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 2000.0,
                "write_interval": 400.0,
                "end_condition": "steadyState",
            },
            "numerical_settings": {
                "div_schemes_profile": "upwind",
                "grad_schemes_profile": "Gauss linear",
                "laplacian_profile": "Gauss linear corrected",
                "solver_tolerances": {
                    "p": 1.0e-07,
                    "U": 1.0e-07,
                    "k": 1.0e-07,
                    "epsilon": 1.0e-07,
                },
                "relaxation_factors": {
                    "p": 0.2,
                    "U": 0.4,
                    "k": 0.4,
                    "epsilon": 0.4,
                },
                "max_iterations": 2000,
                "notes": "Conservative numerics profile for elbow-duct MVP stabilization.",
            },
        },
    )

    report_paths = planner.get_report_paths(case.project_id, case.id)
    result = FoamCaseGeneratorService().generate_case(
        case_id=case.id,
        case_plan_path=str(report_paths["case_plan"]),
        mesh_readiness_path=str(mesh_readiness_path),
        patch_map_path=str(patch_map_path),
        output_dir=str(report_paths["case_plan"].parent),
        db=db_session,
    )

    case_dir = Path(result.case_directory)
    block_mesh_text = (case_dir / "system" / "blockMeshDict").read_text(encoding="utf-8")
    control_dict_text = (case_dir / "system" / "controlDict").read_text(encoding="utf-8")
    fv_schemes_text = (case_dir / "system" / "fvSchemes").read_text(encoding="utf-8")
    fv_solution_text = (case_dir / "system" / "fvSolution").read_text(encoding="utf-8")
    velocity_text = (case_dir / "0" / "U").read_text(encoding="utf-8")
    case_manifest = json.loads(report_paths["case_manifest"].read_text(encoding="utf-8"))

    assert (case_dir / "system" / "blockMeshDict").exists()
    assert "inlet" in block_mesh_text
    assert "outlet" in block_mesh_text
    assert "walls" in block_mesh_text
    assert block_mesh_text.count("hex (") == 3
    assert "forceCoeffs" not in control_dict_text
    assert "endTime         2000.0;" in control_dict_text
    assert "writeInterval   400;" in control_dict_text
    assert "div(phi,U)  bounded Gauss upwind;" in fv_schemes_text
    assert "p               0.2;" in fv_solution_text
    assert "U               0.4;" in fv_solution_text
    assert "internalField uniform (0.2 0.0 0.0);" in velocity_text
    assert "system/blockMeshDict" in case_manifest["required_files"]


def test_elbow_duct_mvp_orchestration_happy_path(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    ElbowDuctBundleFixtureBuilder.write_bundle(bundle_dir)

    class FakeDockerClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def execute(self, command: str, working_dir: str | None = None, timeout: int = 300, save_log: Path | None = None):
            outputs = {
                "blockMesh": "Create time\nCreating block mesh from blockMeshDict\nEnd\n",
                "checkMesh": "\n".join(
                    [
                        "Mesh stats",
                        "    points:           2520",
                        "    faces:            6480",
                        "    cells:            1728",
                        "    Max aspect ratio = 6 OK.",
                        "    Mesh non-orthogonality Max: 0 average: 0",
                        "    Max skewness = 0.0 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 1e-06, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.2, Final residual = 2e-05, No Iterations 3",
                        "smoothSolver:  Solving for Uz, Initial residual = 0.1, Final residual = 1e-05, No Iterations 2",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 8e-05, No Iterations 7",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 42 iterations",
                        "End",
                    ]
                ),
            }
            output = outputs[command]
            if save_log is not None:
                save_log.parent.mkdir(parents=True, exist_ok=True)
                save_log.write_text(output, encoding="utf-8")
            return DockerExecutionResult(
                success=True,
                exit_code=0,
                stdout=output,
                stderr="",
                duration_seconds=0.1,
                log_path=save_log,
            )

    monkeypatch.setattr("services.simple_geometry.internal_flow_mvp.OpenFOAMDockerClient", FakeDockerClient)
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_preflight",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_mesh_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_numerics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_physics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )

    service = ElbowDuctMVPService(repo_root=tmp_path)
    report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "elbow-test.db",
    )

    assert report.fixture_name == "elbow_duct"
    assert report.blockmesh["success"] is True
    assert report.checkmesh["success"] is True
    assert report.solver["success"] is True
    assert report.qa_summary["preflight_passed"] is True
    assert report.qa_summary["mesh_validation_passed"] is True
    assert report.qa_summary["numerics_can_proceed"] is True
    assert report.qa_summary["physics_can_proceed"] is True
    assert Path(report.report_path).exists()


def test_elbow_duct_mvp_rerun_refreshes_existing_case_files(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    ElbowDuctBundleFixtureBuilder.write_bundle(bundle_dir)

    class FakeDockerClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def execute(self, command: str, working_dir: str | None = None, timeout: int = 300, save_log: Path | None = None):
            outputs = {
                "blockMesh": "Create time\nCreating block mesh from blockMeshDict\nEnd\n",
                "checkMesh": "\n".join(
                    [
                        "Mesh stats",
                        "    points:           2520",
                        "    faces:            6480",
                        "    cells:            1728",
                        "    Max aspect ratio = 6 OK.",
                        "    Mesh non-orthogonality Max: 0 average: 0",
                        "    Max skewness = 0.0 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 1e-06, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.2, Final residual = 2e-05, No Iterations 3",
                        "smoothSolver:  Solving for Uz, Initial residual = 0.1, Final residual = 1e-05, No Iterations 2",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 8e-05, No Iterations 7",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 42 iterations",
                        "End",
                    ]
                ),
            }
            output = outputs[command]
            if save_log is not None:
                save_log.parent.mkdir(parents=True, exist_ok=True)
                save_log.write_text(output, encoding="utf-8")
            return DockerExecutionResult(
                success=True,
                exit_code=0,
                stdout=output,
                stderr="",
                duration_seconds=0.1,
                log_path=save_log,
            )

    monkeypatch.setattr("services.simple_geometry.internal_flow_mvp.OpenFOAMDockerClient", FakeDockerClient)
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_preflight",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_mesh_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0, warnings=[]),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_numerics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )
    monkeypatch.setattr(
        "services.simple_geometry.internal_flow_mvp.RunnerService.run_physics_validation",
        lambda self, **kwargs: SimpleNamespace(can_proceed=True, blocking_failures=0),
    )

    service = ElbowDuctMVPService(repo_root=tmp_path)
    first_report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "elbow-rerun-1.db",
    )
    control_dict_path = Path(first_report.generated_case_path) / "system" / "controlDict"
    control_dict_path.write_text("stale controlDict", encoding="utf-8")

    second_report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "elbow-rerun-2.db",
    )
    control_dict_text = (Path(second_report.generated_case_path) / "system" / "controlDict").read_text(
        encoding="utf-8"
    )

    assert "stale controlDict" not in control_dict_text
    assert "endTime         2000.0;" in control_dict_text


def test_runtime_monitor_and_numerics_use_final_residuals() -> None:
    log_content = "\n".join(
        [
            "Starting time loop",
            "Time = 1",
            "smoothSolver:  Solving for Ux, Initial residual = 1.0e-02, Final residual = 9.0e-05, No Iterations 4",
            "smoothSolver:  Solving for Uy, Initial residual = 1.5e-02, Final residual = 8.0e-05, No Iterations 4",
            "smoothSolver:  Solving for Uz, Initial residual = 1.2e-02, Final residual = 7.0e-05, No Iterations 4",
            "GAMG:  Solving for p, Initial residual = 2.0e-01, Final residual = 9.5e-05, No Iterations 6",
            "ExecutionTime = 0.2 s  ClockTime = 0 s",
            "End",
        ]
    )

    runtime_status, residual_summary = RuntimeMonitor().analyze_log(
        log_content=log_content,
        session_id="elbow-demo-session",
        case_id=7002,
    )
    report = NumericsValidationService().run(
        case_id=7002,
        case_status=CaseStatus.RUNNING.value,
        session_id="elbow-demo-session",
        runtime_status=runtime_status.model_dump(mode="json"),
        residual_summary=residual_summary.model_dump(mode="json"),
    )

    assert residual_summary.all_fields_converged is True
    assert all(field.final_residual is not None and field.final_residual <= 1.0e-4 for field in residual_summary.field_records)
    assert report.can_proceed is True
