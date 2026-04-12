"""Targeted tests for the backward-facing-step simple-geometry MVP path."""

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
from services.case_learning import CaseLearningLoopService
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
from services.simple_geometry import BackwardFacingStepMVPService


class BackwardFacingStepBundleFixtureBuilder:
    """Builds a backward-facing-step geometry bundle aligned to the MVP contract."""

    CASE_ID = 7006
    PROJECT_ID = 7006
    GEOMETRY_ID = "backward-facing-step-mvp"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "backward_facing_step",
            "upstream_length_m": 0.4,
            "downstream_length_m": 1.2,
            "inlet_channel_height_m": 0.08,
            "step_height_m": 0.04,
            "total_channel_height_m": 0.12,
            "spanwise_width_m": 0.08,
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "backward_facing_step_3block_proxy",
                "upstream_cells": 20,
                "downstream_cells": 52,
                "lower_channel_cells": 6,
                "upper_channel_cells": 8,
                "spanwise_cells": 6,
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
                        component_id="bfs-inlet",
                        label="inlet",
                        tags=[GeometrySemanticTag.INLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=48,
                        centroid=[0.0, 0.08, 0.0],
                    ),
                    SemanticComponent(
                        component_id="bfs-outlet",
                        label="outlet",
                        tags=[GeometrySemanticTag.OUTLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=84,
                        centroid=[1.6, 0.06, 0.0],
                    ),
                    SemanticComponent(
                        component_id="bfs-wall",
                        label="walls",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        confidence=0.98,
                        cfd_relevant=True,
                        face_count=256,
                        centroid=[0.7, 0.03, 0.0],
                    ),
                    SemanticComponent(
                        component_id="bfs-duct",
                        label="bfs_duct",
                        tags=[GeometrySemanticTag.DUCT],
                        confidence=0.97,
                        cfd_relevant=True,
                        face_count=96,
                        centroid=[1.0, 0.06, 0.0],
                    ),
                ],
                summary=SemanticSummary(
                    total_components=4,
                    cfd_relevant_components=4,
                    by_tag={"inlet": 1, "outlet": 1, "wall": 1, "structure": 1, "duct": 1},
                ),
            ),
            "repair_plan": RepairPlanArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                actions=[
                    RepairAction(
                        action_id="preserve-bfs-openings",
                        action_type=RepairActionType.SEAL_BOUNDARY,
                        target_component_ids=["bfs-inlet", "bfs-outlet"],
                        rationale="Keep explicit inlet and outlet openings for the structured MVP path.",
                    ),
                    RepairAction(
                        action_id="preserve-step-discontinuity",
                        action_type=RepairActionType.MANUAL_REVIEW,
                        target_component_ids=["bfs-wall", "bfs-duct"],
                        rationale="Keep the sudden expansion corner explicit for the deterministic runtime mesh path.",
                    ),
                ],
                can_auto_execute=False,
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="backward_facing_step_blockmesh_v1",
                surface_layer_policy="minimal_wall_layers_for_mvp",
                refinement_targets=[
                    MeshRefinementTarget(
                        target_id="bfs-step-edge-refinement",
                        target_component_ids=["bfs-duct"],
                        semantic_tags=[GeometrySemanticTag.DUCT],
                        refinement_level=MeshRefinementLevel.FINE,
                        rationale="Bias resolution around the sudden expansion corner for deterministic MVP behavior.",
                    ),
                    MeshRefinementTarget(
                        target_id="bfs-wall-refinement",
                        target_component_ids=["bfs-wall"],
                        semantic_tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        refinement_level=MeshRefinementLevel.MEDIUM,
                        rationale="Keep wall resolution moderate for stable runtime.",
                    ),
                ],
                assumptions=["Backward-facing-step MVP prefers a structured three-block blockMesh runtime path."],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="backward_facing_step_internal_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="bfs-inlet-bc",
                        boundary_name="inlet",
                        boundary_role=BoundaryRole.INLET,
                        target_component_ids=["bfs-inlet"],
                        semantic_tags=[GeometrySemanticTag.INLET],
                        condition_type="velocity_inlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="bfs-outlet-bc",
                        boundary_name="outlet",
                        boundary_role=BoundaryRole.OUTLET,
                        target_component_ids=["bfs-outlet"],
                        semantic_tags=[GeometrySemanticTag.OUTLET],
                        condition_type="pressure_outlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="bfs-wall-bc",
                        boundary_name="walls",
                        boundary_role=BoundaryRole.WALL,
                        target_component_ids=["bfs-wall"],
                        semantic_tags=[
                            GeometrySemanticTag.WALL,
                            GeometrySemanticTag.STRUCTURE,
                            GeometrySemanticTag.DUCT,
                        ],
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
                        prior_id="bfs-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.INLET, GeometrySemanticTag.DUCT],
                        vector_value=[0.08, 0.0, 0.0],
                        rationale="Initialize the inlet-aligned flow before the step expansion develops.",
                    ),
                    InitialFieldPrior(
                        prior_id="bfs-p",
                        field_name="p",
                        distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.OUTLET],
                        scalar_value=0.0,
                        rationale="Use outlet gauge pressure as the initial pressure reference.",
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
        id=BackwardFacingStepBundleFixtureBuilder.PROJECT_ID,
        name="Backward Facing Step MVP Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=BackwardFacingStepBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Backward Facing Step MVP Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": BackwardFacingStepBundleFixtureBuilder.GEOMETRY_ID},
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
                "case_id": BackwardFacingStepBundleFixtureBuilder.CASE_ID,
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


def test_backward_facing_step_intake_planning_compatibility(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    BackwardFacingStepBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 0.08,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1800.0,
                "write_interval": 300.0,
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
                "max_iterations": 1800,
                "notes": "Conservative numerics profile for backward-facing-step MVP stabilization.",
            },
        },
    )

    assert plan.case_type == CaseType.INTERNAL_FLOW_STEADY
    assert [boundary.patch_name for boundary in plan.boundary_conditions] == ["inlet", "outlet", "walls"]
    assert plan.mesh_inputs["mesh_strategy"]["global_strategy"] == "backward_facing_step_blockmesh_v1"
    assert plan.runtime_settings.end_time == pytest.approx(1800.0)
    assert plan.runtime_settings.write_interval == pytest.approx(300.0)
    assert plan.numerical_settings.div_schemes_profile == "upwind"
    assert plan.numerical_settings.relaxation_factors["U"] == pytest.approx(0.4)
    assert plan.geometry_planning_inputs is not None
    assert plan.planning_advisory.advisory_only is True
    assert plan.planning_advisory.status == "matched"
    assert plan.planning_advisory.query.geometry_family == "backward_facing_step"
    assert plan.planning_advisory.query.flow_domain == "internal_flow"
    assert plan.planning_advisory.query.flow_regime == "laminar"
    assert set(plan.planning_advisory.matched_entry_ids) == {
        "backward_facing_step_learning_entry",
        "backward_facing_step_benchmark_learning_entry",
    }
    assert {hint.source_entry_id for hint in plan.planning_advisory.hints} == {
        "backward_facing_step_learning_entry",
        "backward_facing_step_benchmark_learning_entry",
    }
    assert any(
        "advisory only" in note.lower()
        for note in plan.planning_advisory.operator_notes
    )
    assert any(
        GeometrySemanticTag.DUCT in component.tags
        for component in plan.geometry_planning_inputs.geometry_semantics.components
    )
    assert plan.geometry_planning_inputs.initial_field_priors.priors[0].region_selector == "internalField"


def test_backward_facing_step_case_generation_outputs(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    BackwardFacingStepBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 0.08,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1800.0,
                "write_interval": 300.0,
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
                "max_iterations": 1800,
                "notes": "Conservative numerics profile for backward-facing-step MVP stabilization.",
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
    case_plan_payload = json.loads(report_paths["case_plan"].read_text(encoding="utf-8"))

    assert (case_dir / "system" / "blockMeshDict").exists()
    assert "inlet" in block_mesh_text
    assert "outlet" in block_mesh_text
    assert "walls" in block_mesh_text
    assert block_mesh_text.count("hex (") == 3
    assert "forceCoeffs" not in control_dict_text
    assert "endTime         1800.0;" in control_dict_text
    assert "writeInterval   300;" in control_dict_text
    assert "div(phi,U)  bounded Gauss upwind;" in fv_schemes_text
    assert "p               0.2;" in fv_solution_text
    assert "U               0.4;" in fv_solution_text
    assert "internalField uniform (0.08 0.0 0.0);" in velocity_text
    assert "system/blockMeshDict" in case_manifest["required_files"]
    assert case_plan_payload["planning_advisory"]["status"] == "matched"
    assert set(case_plan_payload["planning_advisory"]["matched_entry_ids"]) == {
        "backward_facing_step_learning_entry",
        "backward_facing_step_benchmark_learning_entry",
    }


def test_backward_facing_step_planning_advisory_stays_stable_without_matching_entries(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    BackwardFacingStepBundleFixtureBuilder.write_bundle(bundle_dir)
    mesh_readiness_path, patch_map_path = _write_runtime_inputs(tmp_path)
    case = _create_case(db_session)
    empty_learning_root = tmp_path / "empty_learning"

    plan = CasePlannerService(
        case_learning_service=CaseLearningLoopService(knowledge_base_root=empty_learning_root)
    ).plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(mesh_readiness_path),
        patch_map_path=str(patch_map_path),
        geometry_bundle_path=str(bundle_dir),
        user_overrides={"turbulence_model": "laminar", "inlet_velocity": 0.08},
    )

    assert plan.case_type == CaseType.INTERNAL_FLOW_STEADY
    assert [boundary.patch_name for boundary in plan.boundary_conditions] == ["inlet", "outlet", "walls"]
    assert plan.planning_advisory.advisory_only is True
    assert plan.planning_advisory.status == "no_match"
    assert plan.planning_advisory.hints == []
    assert plan.planning_advisory.matched_entry_ids == []


def test_backward_facing_step_mvp_orchestration_happy_path(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    BackwardFacingStepBundleFixtureBuilder.write_bundle(bundle_dir)

    class FakeDockerClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def execute(
            self,
            command: str,
            working_dir: str | None = None,
            timeout: int = 300,
            save_log: Path | None = None,
        ):
            outputs = {
                "blockMesh": "Create time\nCreating block mesh from blockMeshDict\nEnd\n",
                "checkMesh": "\n".join(
                    [
                        "Mesh stats",
                        "    points:           6402",
                        "    faces:            18024",
                        "    cells:            5328",
                        "    Max aspect ratio = 9 OK.",
                        "    Mesh non-orthogonality Max: 6 average: 0.9",
                        "    Max skewness = 0.39 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 7e-07, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.06, Final residual = 2e-06, No Iterations 2",
                        "smoothSolver:  Solving for Uz, Initial residual = 0.03, Final residual = 1e-06, No Iterations 2",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 7e-05, No Iterations 6",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 88 iterations",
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

    service = BackwardFacingStepMVPService(repo_root=tmp_path)
    report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "backward-facing-step-test.db",
    )

    assert report.fixture_name == "backward_facing_step"
    assert report.blockmesh["success"] is True
    assert report.checkmesh["success"] is True
    assert report.solver["success"] is True
    assert report.qa_summary["preflight_passed"] is True
    assert report.qa_summary["mesh_validation_passed"] is True
    assert report.qa_summary["numerics_can_proceed"] is True
    assert report.qa_summary["physics_can_proceed"] is True
    assert Path(report.report_path).exists()
    assert Path(report.generated_case_path).exists()
    assert any("sudden-expansion" in note for note in report.notes)
