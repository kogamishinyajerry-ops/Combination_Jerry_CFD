"""Targeted tests for the straight-pipe simple-geometry MVP path."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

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
from services.runner.monitor import RuntimeMonitor


class StraightPipeBundleFixtureBuilder:
    """Builds a straight-pipe geometry bundle aligned to the MVP contract."""

    CASE_ID = 7001
    PROJECT_ID = 7001
    GEOMETRY_ID = "straight-pipe-mvp"

    @classmethod
    def _simple_geometry_metadata(cls) -> dict:
        return {
            "fixture_type": "straight_pipe",
            "pipe_length_m": 1.0,
            "pipe_radius_m": 0.05,
            "primary_flow_axis": "x",
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "rectangular_proxy",
                "axial_cells": 40,
                "radial_cells": 8,
                "circumferential_cells": 8,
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
                        component_id="straight-pipe-inlet",
                        label="inlet",
                        tags=[GeometrySemanticTag.INLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=64,
                        centroid=[0.0, 0.0, 0.0],
                    ),
                    SemanticComponent(
                        component_id="straight-pipe-outlet",
                        label="outlet",
                        tags=[GeometrySemanticTag.OUTLET],
                        confidence=0.99,
                        cfd_relevant=True,
                        face_count=64,
                        centroid=[1.0, 0.0, 0.0],
                    ),
                    SemanticComponent(
                        component_id="straight-pipe-wall",
                        label="walls",
                        tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.DUCT],
                        confidence=0.97,
                        cfd_relevant=True,
                        face_count=320,
                        centroid=[0.5, 0.05, 0.0],
                    ),
                ],
                summary=SemanticSummary(
                    total_components=3,
                    cfd_relevant_components=3,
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
                        action_id="seal-straight-pipe-openings",
                        action_type=RepairActionType.SEAL_BOUNDARY,
                        target_component_ids=["straight-pipe-inlet", "straight-pipe-outlet"],
                        rationale="Preserve explicit boundary openings for the runtime harness.",
                    )
                ],
                can_auto_execute=True,
            ),
            "mesh_strategy": MeshStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                global_strategy="straight_pipe_blockmesh_v1",
                surface_layer_policy="minimal_wall_layers_for_mvp",
                refinement_targets=[
                    MeshRefinementTarget(
                        target_id="straight-pipe-wall-refinement",
                        target_component_ids=["straight-pipe-wall"],
                        semantic_tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.DUCT],
                        refinement_level=MeshRefinementLevel.MEDIUM,
                        rationale="Moderate wall resolution is enough for the MVP demo.",
                    )
                ],
                assumptions=["Structured blockMesh generation is expected downstream."],
            ),
            "bc_strategy": BCStrategyArtifact(
                case_id=cls.CASE_ID,
                project_id=cls.PROJECT_ID,
                geometry_id=cls.GEOMETRY_ID,
                metadata=metadata,
                strategy_name="straight_pipe_internal_flow_v1",
                boundary_conditions=[
                    BoundaryConditionMapping(
                        boundary_id="straight-pipe-inlet-bc",
                        boundary_name="inlet",
                        boundary_role=BoundaryRole.INLET,
                        target_component_ids=["straight-pipe-inlet"],
                        semantic_tags=[GeometrySemanticTag.INLET],
                        condition_type="velocity_inlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="straight-pipe-outlet-bc",
                        boundary_name="outlet",
                        boundary_role=BoundaryRole.OUTLET,
                        target_component_ids=["straight-pipe-outlet"],
                        semantic_tags=[GeometrySemanticTag.OUTLET],
                        condition_type="pressure_outlet",
                        confidence=0.99,
                    ),
                    BoundaryConditionMapping(
                        boundary_id="straight-pipe-wall-bc",
                        boundary_name="walls",
                        boundary_role=BoundaryRole.WALL,
                        target_component_ids=["straight-pipe-wall"],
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
                        prior_id="straight-pipe-U",
                        field_name="U",
                        distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                        region_selector="internalField",
                        semantic_tags=[GeometrySemanticTag.INLET, GeometrySemanticTag.DUCT],
                        vector_value=[1.5, 0.0, 0.0],
                        rationale="Initialize the straight-pipe core flow directly from the bundle.",
                    ),
                    InitialFieldPrior(
                        prior_id="straight-pipe-p",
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
        id=StraightPipeBundleFixtureBuilder.PROJECT_ID,
        name="Straight Pipe MVP Test Project",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    case = Case(
        id=StraightPipeBundleFixtureBuilder.CASE_ID,
        project_id=project.id,
        name="Straight Pipe MVP Test Case",
        status=CaseStatus.MESHED.value,
        metadata_json={"geometry_id": StraightPipeBundleFixtureBuilder.GEOMETRY_ID},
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
                "case_id": StraightPipeBundleFixtureBuilder.CASE_ID,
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


def test_straight_pipe_intake_planning_compatibility(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    StraightPipeBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 1.5,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 150.0,
                "write_interval": 150.0,
                "end_condition": "steadyState",
            },
        },
    )

    assert plan.case_type == CaseType.INTERNAL_FLOW_STEADY
    assert [boundary.patch_name for boundary in plan.boundary_conditions] == ["inlet", "outlet", "walls"]
    assert plan.mesh_inputs["mesh_strategy"]["global_strategy"] == "straight_pipe_blockmesh_v1"
    assert plan.runtime_settings.end_time == pytest.approx(150.0)
    assert plan.runtime_settings.write_interval == pytest.approx(150.0)
    assert plan.geometry_planning_inputs is not None
    assert plan.geometry_planning_inputs.initial_field_priors.priors[0].region_selector == "internalField"
    assert plan.geometry_planning_inputs.bc_strategy.boundary_conditions[0].boundary_name == "inlet"


def test_straight_pipe_case_generation_outputs(tmp_path: Path, db_session) -> None:
    _configure_path_manager(tmp_path)
    bundle_dir = tmp_path / "bundle"
    StraightPipeBundleFixtureBuilder.write_bundle(bundle_dir)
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
            "inlet_velocity": 1.5,
            "runtime_settings": {
                "start_time": 0.0,
                "end_time": 150.0,
                "write_interval": 150.0,
                "end_condition": "steadyState",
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
    case_manifest = json.loads(report_paths["case_manifest"].read_text(encoding="utf-8"))

    assert (case_dir / "system" / "blockMeshDict").exists()
    assert "inlet" in block_mesh_text
    assert "outlet" in block_mesh_text
    assert "walls" in block_mesh_text
    assert "forceCoeffs" not in control_dict_text
    assert "endTime         150.0;" in control_dict_text
    assert "writeInterval   150;" in control_dict_text
    assert "internalField uniform (1.5 0.0 0.0);" in velocity_text
    assert "system/blockMeshDict" in case_manifest["required_files"]


def test_checkmesh_parser_handles_scientific_notation() -> None:
    metrics = RuntimeMonitor().check_mesh_quality(
        "\n".join(
            [
                "Mesh stats",
                "    points:           3321",
                "    faces:            8384",
                "    cells:            2560",
                "    Max aspect ratio = 50 OK.",
                "    Mesh non-orthogonality Max: 0 average: 0",
                "    Max skewness = 6.2167e-15 OK.",
                "Mesh OK.",
            ]
        )
    )

    assert metrics["mesh_ok"] is True
    assert metrics["max_skewness"] == pytest.approx(6.2167e-15)


def test_runtime_monitor_ignores_sigfpe_startup_banner() -> None:
    log_content = "\n".join(
        [
            'sigFpe : Enabling floating point exception trapping (FOAM_SIGFPE).',
            "Starting time loop",
            "Time = 1s",
            "ExecutionTime = 0.1 s  ClockTime = 0 s",
            "SIMPLE solution converged in 48 iterations",
            "End",
        ]
    )

    runtime_status, _ = RuntimeMonitor().analyze_log(
        log_content=log_content,
        session_id="demo-session",
        case_id=7001,
    )

    assert runtime_status.solver_started is True
    assert runtime_status.solver_completed is True
    assert runtime_status.diverged is False
