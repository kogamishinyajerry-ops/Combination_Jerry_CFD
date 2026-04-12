"""Targeted tests for the simple airfoil-extrusion external-flow MVP path."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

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
from services.simple_geometry import SimpleAirfoilExtrusionMVPService


class SimpleAirfoilExtrusionBundleFixtureBuilder:
    """Build a simple airfoil-extrusion geometry bundle aligned to the MVP contract."""

    CASE_ID = 7005
    PROJECT_ID = 7005
    GEOMETRY_ID = "simple-airfoil-extrusion-mvp"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "simple_airfoil_extrusion",
            "chord_length_m": 0.3,
            "max_thickness_m": 0.04,
            "upstream_length_m": 0.8,
            "downstream_length_m": 1.6,
            "domain_half_height_m": 0.35,
            "spanwise_thickness_m": 0.02,
            "patch_names": {
                "wall": "walls",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "thin_symmetric_airfoil_plate_proxy",
                "upstream_cells": 28,
                "chord_cells": 16,
                "downstream_cells": 56,
                "outer_cross_stream_cells": 18,
                "body_cross_stream_cells": 6,
                "spanwise_cells": 1,
            },
            "runtime_hints": {
                "flow_regime": "external_flow",
                "outer_domain_owner": "runtime_harness",
                "turbulence_model_hint": "laminar",
                "fluid_name": "air",
                "reference_pressure_pa": 0.0,
                "reference_velocity_m_per_s": 0.03,
                "reference_area_m2": 0.006,
                "reference_length_m": 0.3,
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
                        component_id="simple-airfoil-structure",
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
                        action_id="preserve-airfoil-envelope",
                        action_type=RepairActionType.MANUAL_REVIEW,
                        target_component_ids=["simple-airfoil-structure"],
                        rationale="Keep the airfoil envelope intact while the runtime harness owns outer-domain generation.",
                    ),
                ],
                can_auto_execute=False,
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="simple_airfoil_extrusion_blockmesh_v1",
                surface_layer_policy="minimal_wall_layers_for_external_mvp",
                refinement_targets=[
                    MeshRefinementTarget(
                        target_id="simple-airfoil-wall-refinement",
                        target_component_ids=["simple-airfoil-structure"],
                        semantic_tags=[GeometrySemanticTag.STRUCTURE, GeometrySemanticTag.WALL],
                        refinement_level=MeshRefinementLevel.MEDIUM,
                        rationale="Keep airfoil wall resolution moderate for deterministic external-flow runtime.",
                    ),
                ],
                assumptions=["Runtime harness owns the outer-domain box and non-body boundary patches."],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="simple_airfoil_extrusion_external_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="simple-airfoil-wall-bc",
                        boundary_name="walls",
                        boundary_role=BoundaryRole.WALL,
                        target_component_ids=["simple-airfoil-structure"],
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
                        prior_id="simple-airfoil-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.STRUCTURE],
                        vector_value=[0.03, 0.0, 0.0],
                        rationale="Initialize the freestream state directly from the bundle.",
                    ),
                    InitialFieldPrior(
                        prior_id="simple-airfoil-p",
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
        id=SimpleAirfoilExtrusionBundleFixtureBuilder.PROJECT_ID,
        name="Simple Airfoil Extrusion MVP Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=SimpleAirfoilExtrusionBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Simple Airfoil Extrusion MVP Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": SimpleAirfoilExtrusionBundleFixtureBuilder.GEOMETRY_ID},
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
                "case_id": SimpleAirfoilExtrusionBundleFixtureBuilder.CASE_ID,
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


def test_simple_airfoil_extrusion_intake_planning_compatibility(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    SimpleAirfoilExtrusionBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 0.03,
            "outlet_pressure": 0.0,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1600.0,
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
                "max_iterations": 1600,
                "notes": "Conservative external-flow numerics profile for airfoil MVP.",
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
    assert plan.mesh_inputs["mesh_strategy"]["global_strategy"] == "simple_airfoil_extrusion_blockmesh_v1"
    assert plan.geometry_planning_inputs is not None
    assert plan.planning_advisory.advisory_only is True
    assert plan.planning_advisory.status == "matched"
    assert plan.planning_advisory.query.geometry_family == "simple_airfoil_extrusion"
    assert plan.planning_advisory.query.flow_domain == "external_flow"
    assert plan.planning_advisory.query.flow_regime == "laminar"
    assert plan.planning_advisory.matched_entry_ids == ["simple_airfoil_extrusion_learning_entry"]
    assert plan.planning_advisory.query.special_runtime_patches == ["empty_planar_proxy"]
    assert plan.planning_advisory.hints[0].source_entry_id == "simple_airfoil_extrusion_learning_entry"
    assert "special_runtime_patches" in plan.planning_advisory.hints[0].match.matched_dimensions
    assert plan.planning_advisory.hints[0].advisory_only is True
    assert any(
        GeometrySemanticTag.STRUCTURE in component.tags
        for component in plan.geometry_planning_inputs.geometry_semantics.components
    )


def test_simple_airfoil_extrusion_case_generation_outputs(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    SimpleAirfoilExtrusionBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 0.03,
            "outlet_pressure": 0.0,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 1600.0,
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
                "max_iterations": 1600,
                "notes": "Conservative external-flow numerics profile for airfoil MVP.",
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

    assert (case_dir / "system" / "blockMeshDict").exists()
    assert block_mesh_text.count("hex (") == 8
    assert "symmetryTop" in block_mesh_text
    assert "symmetryBottom" in block_mesh_text
    assert "frontAndBack" in block_mesh_text
    assert "type symmetry;" in block_mesh_text
    assert "type empty;" in block_mesh_text
    assert "forceCoeffs" in control_dict_text
    assert "patches" in control_dict_text and "(walls);" in control_dict_text
    assert "internalField uniform (0.03 0.0 0.0);" in velocity_text
    assert "symmetryTop" in velocity_text and "type symmetry;" in velocity_text
    assert "frontAndBack" in velocity_text and "type empty;" in velocity_text
    assert "frontAndBack" in pressure_text and "type empty;" in pressure_text


def test_simple_airfoil_extrusion_mvp_orchestration_happy_path(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    SimpleAirfoilExtrusionBundleFixtureBuilder.write_bundle(bundle_dir)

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
                        "    points:           6200",
                        "    faces:            18200",
                        "    cells:            4032",
                        "    Max aspect ratio = 8 OK.",
                        "    Mesh non-orthogonality Max: 10 average: 1.4",
                        "    Max skewness = 0.42 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "forceCoeffs output:",
                        "1 0.02 0.18 0.0",
                        "2 0.01 0.17 0.0",
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 5e-07, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.1, Final residual = 2e-06, No Iterations 2",
                        "smoothSolver:  Solving for Uz, Initial residual = 0.1, Final residual = 2e-06, No Iterations 2",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 6e-05, No Iterations 5",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 92 iterations",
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

    service = SimpleAirfoilExtrusionMVPService(repo_root=tmp_path)
    report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "simple-airfoil-extrusion-test.db",
    )

    assert report.fixture_name == "simple_airfoil_extrusion"
    assert report.blockmesh["success"] is True
    assert report.checkmesh["success"] is True
    assert report.solver["success"] is True
    assert report.qa_summary["preflight_passed"] is True
    assert report.qa_summary["mesh_validation_passed"] is True
    assert report.qa_summary["numerics_can_proceed"] is True
    assert report.qa_summary["physics_can_proceed"] is True
    assert Path(report.generated_case_path).exists()
    assert Path(report.report_path).exists()


def test_simple_airfoil_extrusion_runtime_report_can_be_learned(tmp_path: Path) -> None:
    knowledge_root = tmp_path / "knowledge"
    report_path = Path(
        "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007005/case_007005/artifacts/demo/simple_airfoil_extrusion_mvp_report.json"
    )

    entry = CaseLearningLoopService(
        repo_root=Path("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench"),
        knowledge_base_root=knowledge_root,
    ).build_entry_from_artifacts(case_summary_path=report_path)

    assert entry.entry_id == "simple_airfoil_extrusion_learning_entry"
    assert entry.flow_domain == "external_flow"
    assert entry.flow_regime == "laminar"
    assert "empty_planar_proxy" in entry.bc_pattern.special_runtime_patches
    assert set(entry.bc_pattern.boundary_roles) == {"empty", "inlet", "outlet", "symmetry", "wall"}
    assert entry.metadata["primary_artifact_kind"] == "runtime_report"
