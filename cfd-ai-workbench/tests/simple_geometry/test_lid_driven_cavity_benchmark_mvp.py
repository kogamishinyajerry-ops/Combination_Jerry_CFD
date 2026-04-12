"""Targeted tests for the Phase 1 lid-driven-cavity benchmark case."""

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
from services.case_planner.schemas import BCType, BoundaryRole, CaseType
from services.foam_case_generator import FoamCaseGeneratorService
from services.geometry_intake import (
    BCStrategyArtifact,
    BoundaryConditionMapping,
    BoundaryRole as IntakeBoundaryRole,
    GeometrySemanticTag,
    GeometrySemanticsArtifact,
    InitialFieldDistribution,
    InitialFieldPrior,
    InitialFieldPriorsArtifact,
    MeshStrategyArtifact,
    RepairPlanArtifact,
    SemanticComponent,
    SemanticSummary,
)
from services.simple_geometry import LidDrivenCavityBenchmarkMVPService


class LidDrivenCavityBundleFixtureBuilder:
    """Build a minimum-runnable lid-driven-cavity benchmark bundle."""

    CASE_ID = 7201
    PROJECT_ID = 7201
    GEOMETRY_ID = "lid-driven-cavity-re1000-phase1"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "lid_driven_cavity",
            "cavity_length_m": 1.0,
            "cavity_height_m": 1.0,
            "spanwise_width_m": 0.001,
            "patch_names": {
                "lid": "lid",
                "bottom_wall": "bottomWall",
                "left_wall": "leftWall",
                "right_wall": "rightWall",
                "front_and_back": "frontAndBack",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "lid_driven_cavity_single_block_proxy_2d",
                "x_cells": 64,
                "y_cells": 64,
                "spanwise_cells": 1,
                "planar_2d_proxy": True,
            },
            "runtime_hints": {
                "flow_regime": "internal_flow",
                "turbulence_model_hint": "laminar",
                "lid_velocity_m_s": 1.0,
                "kinematic_viscosity_m2_s": 0.001,
                "density_kg_m3": 1.0,
                "front_back_patch_type": "empty",
            },
            "benchmark_alignment": {
                "reference_id": "lid_driven_cavity",
                "phase": "phase1_minimum_runnable",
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
                        component_id="cavity-lid",
                        label="lid",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        confidence=0.99,
                        cfd_relevant=True,
                    ),
                    SemanticComponent(
                        component_id="cavity-bottom",
                        label="bottomWall",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        confidence=0.99,
                        cfd_relevant=True,
                    ),
                    SemanticComponent(
                        component_id="cavity-left",
                        label="leftWall",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        confidence=0.99,
                        cfd_relevant=True,
                    ),
                    SemanticComponent(
                        component_id="cavity-right",
                        label="rightWall",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                        confidence=0.99,
                        cfd_relevant=True,
                    ),
                ],
                summary=SemanticSummary(
                    total_components=4,
                    cfd_relevant_components=4,
                    by_tag={"wall": 4, "structure": 4},
                ),
            ),
            "repair_plan": RepairPlanArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                actions=[],
                can_auto_execute=False,
                risk_notes=[
                    "Phase 1 cavity benchmark stays intentionally minimal and does not claim profile-level validation.",
                ],
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="lid_driven_cavity_blockmesh_v1",
                surface_layer_policy="none_for_phase1_planar_cavity",
                assumptions=[
                    "Closed cavity Phase 1 uses a single structured square blockMesh cavity with a planar 2D proxy.",
                ],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="lid_driven_cavity_internal_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="lid-bc",
                        boundary_name="lid",
                        boundary_role=IntakeBoundaryRole.WALL,
                        target_component_ids=["cavity-lid"],
                        semantic_tags=[GeometrySemanticTag.WALL],
                        condition_type="moving_wall_velocity",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="bottom-bc",
                        boundary_name="bottomWall",
                        boundary_role=IntakeBoundaryRole.WALL,
                        target_component_ids=["cavity-bottom"],
                        semantic_tags=[GeometrySemanticTag.WALL],
                        condition_type="no_slip_wall",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="left-bc",
                        boundary_name="leftWall",
                        boundary_role=IntakeBoundaryRole.WALL,
                        target_component_ids=["cavity-left"],
                        semantic_tags=[GeometrySemanticTag.WALL],
                        condition_type="no_slip_wall",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="right-bc",
                        boundary_name="rightWall",
                        boundary_role=IntakeBoundaryRole.WALL,
                        target_component_ids=["cavity-right"],
                        semantic_tags=[GeometrySemanticTag.WALL],
                        condition_type="no_slip_wall",
                        confidence=0.99,
                    ),
                ],
                assumptions=[
                    "Closed cavity benchmark intentionally has no inlet/outlet pair; the lid is encoded as a moving wall.",
                ],
            ),
            "initial_field_priors": InitialFieldPriorsArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                priors=[
                    InitialFieldPrior(
                        prior_id="cavity-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        vector_value=[0.0, 0.0, 0.0],
                        rationale="Phase 1 cavity starts from rest and is driven only by the moving lid boundary.",
                    ),
                    InitialFieldPrior(
                        prior_id="cavity-p",
                        field_name="p",
                        distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                        region_selector="internalField",
                        scalar_value=0.0,
                        rationale="Use a zero-gauge pressure initialization for the closed cavity benchmark.",
                    ),
                ],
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
        id=LidDrivenCavityBundleFixtureBuilder.PROJECT_ID,
        name="Lid Driven Cavity Benchmark Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=LidDrivenCavityBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Lid Driven Cavity Benchmark Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": LidDrivenCavityBundleFixtureBuilder.GEOMETRY_ID},
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)
    return case


def test_lid_driven_cavity_planning_encodes_moving_lid(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    LidDrivenCavityBundleFixtureBuilder.write_bundle(bundle_dir)
    case = _create_case(db_session)
    service = LidDrivenCavityBenchmarkMVPService(repo_root=tmp_path)
    runtime_inputs = service._write_runtime_inputs(
        bundle_dir=bundle_dir,
        project_id=case.project_id,
        case_id=case.id,
    )

    plan = CasePlannerService().plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(runtime_inputs["mesh_readiness"]),
        patch_map_path=str(runtime_inputs["patch_map"]),
        geometry_bundle_path=str(bundle_dir),
        user_overrides=service._build_user_overrides(bundle_dir),
    )

    assert plan.case_type == CaseType.INTERNAL_FLOW_STEADY
    assert [boundary.patch_name for boundary in plan.boundary_conditions] == [
        "lid",
        "bottomWall",
        "leftWall",
        "rightWall",
        "frontAndBack",
    ]
    lid_bc = next(boundary for boundary in plan.boundary_conditions if boundary.patch_name == "lid")
    assert lid_bc.role == BoundaryRole.WALL
    assert lid_bc.bc_type == BCType.MOVING_WALL_VELOCITY
    assert lid_bc.value == pytest.approx(1.0)
    front_back_bc = next(boundary for boundary in plan.boundary_conditions if boundary.patch_name == "frontAndBack")
    assert front_back_bc.role == BoundaryRole.EMPTY
    assert "No inlet boundary detected" not in plan.warnings
    assert "No outlet or farfield boundary detected" not in plan.warnings


def test_lid_driven_cavity_case_generation_outputs_closed_cavity(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    LidDrivenCavityBundleFixtureBuilder.write_bundle(bundle_dir)
    case = _create_case(db_session)
    benchmark_service = LidDrivenCavityBenchmarkMVPService(repo_root=tmp_path)
    runtime_inputs = benchmark_service._write_runtime_inputs(
        bundle_dir=bundle_dir,
        project_id=case.project_id,
        case_id=case.id,
    )
    planner = CasePlannerService()
    planner.plan_case_with_intake(
        case=case,
        db=db_session,
        mesh_readiness_path=str(runtime_inputs["mesh_readiness"]),
        patch_map_path=str(runtime_inputs["patch_map"]),
        geometry_bundle_path=str(bundle_dir),
        user_overrides=benchmark_service._build_user_overrides(bundle_dir),
    )

    report_paths = planner.get_report_paths(case.project_id, case.id)
    result = FoamCaseGeneratorService().generate_case(
        case_id=case.id,
        case_plan_path=str(report_paths["case_plan"]),
        mesh_readiness_path=str(runtime_inputs["mesh_readiness"]),
        patch_map_path=str(runtime_inputs["patch_map"]),
        output_dir=str(report_paths["case_plan"].parent),
        db=db_session,
    )

    case_dir = Path(result.case_directory)
    block_mesh_text = (case_dir / "system" / "blockMeshDict").read_text(encoding="utf-8")
    velocity_text = (case_dir / "0" / "U").read_text(encoding="utf-8")

    assert "lid" in block_mesh_text
    assert "bottomWall" in block_mesh_text
    assert "leftWall" in block_mesh_text
    assert "rightWall" in block_mesh_text
    assert "frontAndBack" in block_mesh_text
    assert "type empty;" in block_mesh_text
    assert "inlet" not in block_mesh_text
    assert "outlet" not in block_mesh_text

    assert "lid" in velocity_text
    assert "type movingWallVelocity;" in velocity_text
    assert "value uniform (1.0 0 0);" in velocity_text
    assert "bottomWall" in velocity_text
    assert "value uniform (0 0 0);" in velocity_text
    assert "frontAndBack" in velocity_text
    assert "type empty;" in velocity_text


def test_lid_driven_cavity_benchmark_service_happy_path(tmp_path: Path, monkeypatch) -> None:
    bundle_dir = tmp_path / "bundle"
    LidDrivenCavityBundleFixtureBuilder.write_bundle(bundle_dir)

    class FakeDockerClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def execute(
            self,
            command: str,
            working_dir: str | None = None,
            timeout: int | None = None,
            save_log: Path | None = None,
        ) -> DockerExecutionResult:
            outputs = {
                "blockMesh": "\n".join(
                    [
                        "Create time",
                        "Creating block mesh from \"system/blockMeshDict\"",
                        "Creating patches",
                        "End",
                    ]
                ),
                "checkMesh": "\n".join(
                    [
                        "Mesh stats",
                        "    points:           8450",
                        "    faces:            16640",
                        "    cells:            4096",
                        "    Max aspect ratio = 1 OK.",
                        "    Mesh non-orthogonality Max: 0 average: 0",
                        "    Max skewness = 0 OK.",
                        "Mesh OK.",
                    ]
                ),
                "simpleFoam": "\n".join(
                    [
                        "Starting time loop",
                        "Time = 1",
                        "smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 5e-08, No Iterations 4",
                        "smoothSolver:  Solving for Uy, Initial residual = 0.2, Final residual = 8e-08, No Iterations 3",
                        "GAMG:  Solving for p, Initial residual = 1, Final residual = 9e-07, No Iterations 7",
                        "ExecutionTime = 0.2 s  ClockTime = 0 s",
                        "SIMPLE solution converged in 140 iterations",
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

    service = LidDrivenCavityBenchmarkMVPService(repo_root=tmp_path)
    report = service.run(
        bundle_path=bundle_dir,
        db_path=tmp_path / "lid-driven-cavity-test.db",
    )

    assert report.fixture_name == "lid_driven_cavity_benchmark"
    assert report.blockmesh["success"] is True
    assert report.checkmesh["success"] is True
    assert report.solver["success"] is True
    assert report.qa_summary["preflight_passed"] is True
    assert report.qa_summary["mesh_validation_passed"] is True
    assert report.qa_summary["numerics_can_proceed"] is True
    assert report.qa_summary["physics_can_proceed"] is True
    assert Path(report.report_path).exists()
    assert Path(report.generated_case_path).exists()
    assert any("closed cavity" in note.lower() for note in report.notes)
