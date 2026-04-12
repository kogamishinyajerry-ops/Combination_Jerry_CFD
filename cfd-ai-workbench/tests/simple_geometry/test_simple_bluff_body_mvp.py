"""Targeted tests for the simple bluff-body external-flow MVP path."""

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
from services.simple_geometry import SimpleBluffBodyMVPService


class SimpleBluffBodyBundleFixtureBuilder:
    """Builds a simple bluff-body geometry bundle aligned to the MVP contract."""

    CASE_ID = 7004
    PROJECT_ID = 7004
    GEOMETRY_ID = "simple-bluff-body-mvp"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "simple_bluff_body",
            "body_size_m": 0.1,
            "upstream_length_m": 0.6,
            "downstream_length_m": 1.2,
            "domain_half_height_m": 0.4,
            "spanwise_thickness_m": 0.02,
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
                "symmetry_top": "symmetryTop",
                "symmetry_bottom": "symmetryBottom",
                "front_and_back": "frontAndBack",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "square_cylinder_2d_proxy",
                "upstream_cells": 24,
                "body_cells": 8,
                "downstream_cells": 48,
                "outer_cross_stream_cells": 20,
                "body_cross_stream_cells": 8,
                "spanwise_cells": 1,
            },
            "runtime_hints": {
                "flow_regime": "external_flow",
                "outer_domain_owner": "runtime_harness",
                "turbulence_model_hint": "laminar",
                "fluid_name": "air",
                "reference_pressure_pa": 0.0,
                "reference_velocity_m_per_s": 0.02,
                "reference_area_m2": 0.002,
                "reference_length_m": 0.1,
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
                        component_id="simple-bluff-body-structure",
                        label="walls",
                        tags=[GeometrySemanticTag.STRUCTURE, GeometrySemanticTag.WALL],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=64,
                        centroid=[0.0, 0.0, 0.0],
                    ),
                ],
                summary=SemanticSummary(
                    total_components=1,
                    cfd_relevant_components=1,
                    by_tag={"structure": 1, "wall": 1},
                ),
            ),
            "repair_plan": RepairPlanArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                actions=[
                    RepairAction(
                        action_id="preserve-square-cylinder-envelope",
                        action_type=RepairActionType.MANUAL_REVIEW,
                        target_component_ids=["simple-bluff-body-structure"],
                        rationale="Keep the body envelope intact while the runtime harness owns outer-domain generation.",
                    ),
                ],
                can_auto_execute=False,
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="simple_bluff_body_blockmesh_v1",
                surface_layer_policy="minimal_wall_layers_for_external_mvp",
                refinement_targets=[
                    MeshRefinementTarget(
                        target_id="simple-bluff-body-wall-refinement",
                        target_component_ids=["simple-bluff-body-structure"],
                        semantic_tags=[GeometrySemanticTag.STRUCTURE, GeometrySemanticTag.WALL],
                        refinement_level=MeshRefinementLevel.MEDIUM,
                        rationale="Keep body wall resolution moderate for deterministic external-flow runtime.",
                    ),
                ],
                assumptions=["Runtime harness owns the outer-domain box and non-body boundary patches."],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="simple_bluff_body_external_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="simple-bluff-body-wall-bc",
                        boundary_name="walls",
                        boundary_role=BoundaryRole.WALL,
                        target_component_ids=["simple-bluff-body-structure"],
                        semantic_tags=[GeometrySemanticTag.STRUCTURE, GeometrySemanticTag.WALL],
                        condition_type="no_slip_wall",
                        confidence=0.99,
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
                        prior_id="simple-bluff-body-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.STRUCTURE],
                        vector_value=[0.02, 0.0, 0.0],
                        rationale="Initialize the freestream state directly from the bundle.",
                    ),
                    InitialFieldPrior(
                        prior_id="simple-bluff-body-p",
                        field_name="p",
                        distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                        region_selector="internalField",
                        semantic_tags=[],
                        scalar_value=0.0,
                        rationale="Use a zero-gauge reference pressure for the MVP.",
                    ),
                ],
                assumptions=["External-flow MVP uses internalField priors for deterministic initialization."],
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
        id=SimpleBluffBodyBundleFixtureBuilder.PROJECT_ID,
        name="Simple Bluff Body MVP Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=SimpleBluffBodyBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Simple Bluff Body MVP Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": SimpleBluffBodyBundleFixtureBuilder.GEOMETRY_ID},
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
                "case_id": SimpleBluffBodyBundleFixtureBuilder.CASE_ID,
                "patches": [
                    {"patch_name": "inlet", "patch_type": "inlet", "confidence": 1.0},
                    {"patch_name": "outlet", "patch_type": "outlet", "confidence": 1.0},
                    {"patch_name": "symmetryTop", "patch_type": "symmetry", "confidence": 1.0},
                    {"patch_name": "symmetryBottom", "patch_type": "symmetry", "confidence": 1.0},
                    {"patch_name": "frontAndBack", "patch_type": "empty", "confidence": 1.0},
                    {"patch_name": "walls", "patch_type": "wall", "confidence": 0.99},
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


def test_simple_bluff_body_intake_planning_compatibility(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    SimpleBluffBodyBundleFixtureBuilder.write_bundle(bundle_dir)
    mesh_readiness_path, patch_map_path = _write_runtime_inputs(tmp_path)
    case = _create_case(db_session)

    plan = CasePlannerService().plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(mesh_readiness_path),
        patch_map_path=str(patch_map_path),
        geometry_bundle_path=str(bundle_dir),
        user_overrides={
            "case_type": "external_flow_steady",
            "turbulence_model": "laminar",
            "inlet_velocity": 0.02,
            "outlet_pressure": 0.0,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1400.0,
                "write_interval": 200.0,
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
                    "p": 0.3,
                    "U": 0.35,
                    "k": 0.45,
                    "epsilon": 0.45,
                },
                "max_iterations": 1400,
                "notes": "Conservative external-flow numerics profile for bluff-body MVP.",
            },
        },
    )

    patch_names = {boundary.patch_name for boundary in plan.boundary_conditions}
    patch_roles = {boundary.role.value for boundary in plan.boundary_conditions}

    assert plan.case_type == CaseType.EXTERNAL_FLOW_STEADY
    assert patch_names == {
        "inlet",
        "outlet",
        "symmetryTop",
        "symmetryBottom",
        "frontAndBack",
        "walls",
    }
    assert patch_roles == {"inlet", "outlet", "symmetry", "empty", "wall"}
    assert plan.mesh_inputs["mesh_strategy"]["global_strategy"] == "simple_bluff_body_blockmesh_v1"
    assert plan.geometry_planning_inputs is not None
    assert any(
        GeometrySemanticTag.STRUCTURE in component.tags
        for component in plan.geometry_planning_inputs.geometry_semantics.components
    )


def test_simple_bluff_body_case_generation_outputs(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    SimpleBluffBodyBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "case_type": "external_flow_steady",
            "turbulence_model": "laminar",
            "inlet_velocity": 0.02,
            "outlet_pressure": 0.0,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1400.0,
                "write_interval": 200.0,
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
                    "p": 0.3,
                    "U": 0.35,
                    "k": 0.45,
                    "epsilon": 0.45,
                },
                "max_iterations": 1400,
                "notes": "Conservative external-flow numerics profile for bluff-body MVP.",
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
    velocity_text = (case_dir / "0" / "U").read_text(encoding="utf-8")
    pressure_text = (case_dir / "0" / "p").read_text(encoding="utf-8")
    case_manifest = json.loads(report_paths["case_manifest"].read_text(encoding="utf-8"))

    assert (case_dir / "system" / "blockMeshDict").exists()
    assert block_mesh_text.count("hex (") == 8
    assert "symmetryTop" in block_mesh_text
    assert "symmetryBottom" in block_mesh_text
    assert "frontAndBack" in block_mesh_text
    assert "type symmetry;" in block_mesh_text
    assert "type empty;" in block_mesh_text
    assert "forceCoeffs" in control_dict_text
    assert "patches" in control_dict_text and "(walls);" in control_dict_text
    assert "internalField uniform (0.02 0.0 0.0);" in velocity_text
    assert "symmetryTop" in velocity_text and "type symmetry;" in velocity_text
    assert "frontAndBack" in velocity_text and "type empty;" in velocity_text
    assert "frontAndBack" in pressure_text and "type empty;" in pressure_text
    assert "system/blockMeshDict" in case_manifest["required_files"]


def test_simple_bluff_body_mvp_orchestration_happy_path(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    SimpleBluffBodyBundleFixtureBuilder.write_bundle(bundle_dir)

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
                        "    points:           5400",
                        "    faces:            16100",
                        "    cells:            3600",
                        "    Max aspect ratio = 9 OK.",
                        "    Mesh non-orthogonality Max: 12 average: 1.5",
                        "    Max skewness = 0.48 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "forceCoeffs output:",
                        "1 1.15 0.02 0.0",
                        "2 1.10 0.01 0.0",
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 5e-07, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.1, Final residual = 2e-06, No Iterations 2",
                        "smoothSolver:  Solving for Uz, Initial residual = 0.1, Final residual = 2e-06, No Iterations 2",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 6e-05, No Iterations 5",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 84 iterations",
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

    service = SimpleBluffBodyMVPService(repo_root=tmp_path)
    report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "simple-bluff-body-test.db",
    )

    assert report.fixture_name == "simple_bluff_body"
    assert report.blockmesh["success"] is True
    assert report.checkmesh["success"] is True
    assert report.solver["success"] is True
    assert report.qa_summary["preflight_passed"] is True
    assert report.qa_summary["mesh_validation_passed"] is True
    assert report.qa_summary["numerics_can_proceed"] is True
    assert report.qa_summary["physics_can_proceed"] is True
    assert Path(report.generated_case_path).exists()
    assert Path(report.report_path).exists()
