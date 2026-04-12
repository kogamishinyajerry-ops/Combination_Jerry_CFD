"""Targeted tests for geometry intelligence intake contracts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


class GeometryIntakeFixtureBuilder:
    """Builds a valid geometry intelligence bundle for tests."""

    CASE_ID = 101
    PROJECT_ID = 202
    GEOMETRY_ID = "geom-001"

    @classmethod
    def build_bundle_models(cls):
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

        semantics = GeometrySemanticsArtifact(
            case_id=cls.CASE_ID,
            project_id=cls.PROJECT_ID,
            geometry_id=cls.GEOMETRY_ID,
            components=[
                SemanticComponent(
                    component_id="inlet-1",
                    label="engine intake",
                    tags=[GeometrySemanticTag.INLET],
                    confidence=0.94,
                    cfd_relevant=True,
                    face_count=320,
                    centroid=[0.0, 1.0, 0.0],
                ),
                SemanticComponent(
                    component_id="outlet-1",
                    label="engine exhaust",
                    tags=[GeometrySemanticTag.OUTLET],
                    confidence=0.91,
                    cfd_relevant=True,
                    face_count=280,
                    centroid=[4.0, 1.0, 0.0],
                ),
                SemanticComponent(
                    component_id="blade-1",
                    label="fan blade",
                    tags=[GeometrySemanticTag.BLADE],
                    confidence=0.88,
                    cfd_relevant=True,
                    face_count=640,
                    centroid=[1.0, 1.0, 0.0],
                ),
                SemanticComponent(
                    component_id="casing-1",
                    label="duct wall",
                    tags=[GeometrySemanticTag.WALL, GeometrySemanticTag.STRUCTURE],
                    confidence=0.86,
                    cfd_relevant=True,
                    face_count=920,
                    centroid=[2.0, 1.0, 0.0],
                ),
            ],
            summary=SemanticSummary(
                total_components=4,
                cfd_relevant_components=4,
                by_tag={"inlet": 1, "outlet": 1, "blade": 1, "wall": 1, "structure": 1},
            ),
        )

        repair_plan = RepairPlanArtifact(
            case_id=cls.CASE_ID,
            project_id=cls.PROJECT_ID,
            geometry_id=cls.GEOMETRY_ID,
            actions=[
                RepairAction(
                    action_id="repair-1",
                    action_type=RepairActionType.PRESERVE_CLEARANCE,
                    target_component_ids=["blade-1"],
                    rationale="Maintain rotating blade tip clearance during stitching.",
                    blocking=True,
                ),
                RepairAction(
                    action_id="repair-2",
                    action_type=RepairActionType.STITCH_GAP,
                    target_component_ids=["casing-1", "outlet-1"],
                    rationale="Bridge stationary casing gap ahead of meshing.",
                ),
            ],
            can_auto_execute=True,
        )

        mesh_strategy = MeshStrategyArtifact(
            case_id=cls.CASE_ID,
            project_id=cls.PROJECT_ID,
            geometry_id=cls.GEOMETRY_ID,
            global_strategy="snappy_with_local_refinement",
            surface_layer_policy="wall_layers_default",
            honor_repair_constraints=True,
            refinement_targets=[
                MeshRefinementTarget(
                    target_id="mesh-target-1",
                    target_component_ids=["blade-1"],
                    semantic_tags=[GeometrySemanticTag.BLADE],
                    refinement_level=MeshRefinementLevel.EXTRA_FINE,
                    rationale="Capture blade loading and clearance flow.",
                )
            ],
        )

        bc_strategy = BCStrategyArtifact(
            case_id=cls.CASE_ID,
            project_id=cls.PROJECT_ID,
            geometry_id=cls.GEOMETRY_ID,
            strategy_name="engine_internal_flow_default",
            boundary_conditions=[
                BoundaryConditionMapping(
                    boundary_id="bc-1",
                    boundary_name="inlet_main",
                    boundary_role=BoundaryRole.INLET,
                    target_component_ids=["inlet-1"],
                    semantic_tags=[GeometrySemanticTag.INLET],
                    condition_type="velocity_inlet",
                    confidence=0.92,
                ),
                BoundaryConditionMapping(
                    boundary_id="bc-2",
                    boundary_name="outlet_main",
                    boundary_role=BoundaryRole.OUTLET,
                    target_component_ids=["outlet-1"],
                    semantic_tags=[GeometrySemanticTag.OUTLET],
                    condition_type="pressure_outlet",
                    confidence=0.90,
                ),
                BoundaryConditionMapping(
                    boundary_id="bc-3",
                    boundary_name="walls",
                    boundary_role=BoundaryRole.WALL,
                    target_component_ids=["blade-1", "casing-1"],
                    semantic_tags=[GeometrySemanticTag.BLADE, GeometrySemanticTag.WALL],
                    condition_type="no_slip_wall",
                    confidence=0.89,
                ),
            ],
        )

        initial_field_priors = InitialFieldPriorsArtifact(
            case_id=cls.CASE_ID,
            project_id=cls.PROJECT_ID,
            geometry_id=cls.GEOMETRY_ID,
            priors=[
                InitialFieldPrior(
                    prior_id="prior-u",
                    field_name="U",
                    distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                    region_selector="internalField",
                    semantic_tags=[GeometrySemanticTag.INLET],
                    vector_value=[50.0, 0.0, 0.0],
                    rationale="Initialize flow along the intake axis.",
                ),
                InitialFieldPrior(
                    prior_id="prior-p",
                    field_name="p",
                    distribution=InitialFieldDistribution.UNIFORM_SCALAR,
                    region_selector="internalField",
                    scalar_value=0.0,
                    rationale="Start from ambient gauge pressure.",
                ),
            ],
        )

        return {
            "geometry_semantics": semantics,
            "repair_plan": repair_plan,
            "mesh_strategy": mesh_strategy,
            "bc_strategy": bc_strategy,
            "initial_field_priors": initial_field_priors,
        }

    @classmethod
    def write_bundle(cls, bundle_dir: Path, *, overrides: dict[str, dict] | None = None, skip: set[str] | None = None):
        overrides = overrides or {}
        skip = skip or set()
        models = cls.build_bundle_models()

        for artifact_type, model in models.items():
            if artifact_type in skip:
                continue
            payload = model.model_dump(mode="json")
            payload.update(overrides.get(artifact_type, {}))
            (bundle_dir / f"{artifact_type}.json").write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )

        return models


class TestGeometryIntakeService:
    """Service behavior tests for the intake contract."""

    def test_valid_bundle_passes(self, tmp_path: Path):
        from services.geometry_intake import GeometryIntakeService

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        GeometryIntakeFixtureBuilder.write_bundle(bundle_dir)

        service = GeometryIntakeService()
        report = service.run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        assert report.can_proceed is True
        assert report.blocking_failures == 0
        assert report.recommended_next_stage == "physics_planning"
        assert len(report.consumed_artifacts) == 5
        assert all(item.status == "passed" for item in report.consumed_artifacts)
        assert report.summary.failed == 0

    def test_missing_artifact_fails(self, tmp_path: Path):
        from services.geometry_intake import GeometryIntakeService

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        GeometryIntakeFixtureBuilder.write_bundle(bundle_dir, skip={"bc_strategy"})

        report = GeometryIntakeService().run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        assert report.can_proceed is False
        assert report.recommended_next_stage == "needs_review"
        assert any(
            item.artifact_type == "bc_strategy" and item.exists is False
            for item in report.consumed_artifacts
        )
        assert any(
            check.check_id == "GEOM-ARTIFACT-BC_STRATEGY" and check.status == "failed"
            for check in report.validation_checks
        )

    def test_mismatched_ids_fail(self, tmp_path: Path):
        from services.geometry_intake import GeometryIntakeService

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        GeometryIntakeFixtureBuilder.write_bundle(
            bundle_dir,
            overrides={"mesh_strategy": {"project_id": 999}},
        )

        report = GeometryIntakeService().run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        assert report.can_proceed is False
        assert any(
            check.check_id == "GEOM-ID-PROJECT" and check.status == "failed"
            for check in report.validation_checks
        )

    def test_unsupported_schema_version_fails(self, tmp_path: Path):
        from services.geometry_intake import GeometryIntakeService

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        GeometryIntakeFixtureBuilder.write_bundle(
            bundle_dir,
            overrides={"geometry_semantics": {"schema_version": "geometry-intelligence/v0"}},
        )

        report = GeometryIntakeService().run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        assert report.can_proceed is False
        assert any(
            check.check_id == "GEOM-SCHEMA-VERSION-GEOMETRY_SEMANTICS" and check.status == "failed"
            for check in report.validation_checks
        )

    def test_inconsistent_semantics_vs_bc_strategy_routes_to_review(self, tmp_path: Path):
        from services.geometry_intake import GeometryIntakeService

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        GeometryIntakeFixtureBuilder.write_bundle(
            bundle_dir,
            overrides={
                "bc_strategy": {
                    "boundary_conditions": [
                        {
                            "boundary_id": "bc-2",
                            "boundary_name": "outlet_main",
                            "boundary_role": "outlet",
                            "target_component_ids": ["outlet-1"],
                            "semantic_tags": ["outlet"],
                            "condition_type": "pressure_outlet",
                            "confidence": 0.90,
                            "notes": [],
                        },
                        {
                            "boundary_id": "bc-3",
                            "boundary_name": "walls",
                            "boundary_role": "wall",
                            "target_component_ids": ["blade-1", "casing-1"],
                            "semantic_tags": ["blade", "wall"],
                            "condition_type": "no_slip_wall",
                            "confidence": 0.89,
                            "notes": [],
                        },
                    ]
                }
            },
        )

        report = GeometryIntakeService().run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        assert report.can_proceed is False
        assert report.recommended_next_stage == "needs_review"
        assert any(
            check.check_id == "GEOM-BC-INLET-COVERAGE" and check.status == "failed"
            for check in report.validation_checks
        )


class TestGeometryIntakePersistence:
    """ArtifactStore extensions for geometry intake artifacts."""

    def test_artifact_store_saves_and_loads_geometry_intake_artifacts(self, tmp_path: Path):
        from core.storage.artifact_store import ArtifactStore
        from services.geometry_intake import GeometryIntakeReport, GeometryIntakeService
        from services.geometry_intake.schemas import (
            BCStrategyArtifact,
            GeometrySemanticsArtifact,
            InitialFieldPriorsArtifact,
            MeshStrategyArtifact,
            RepairPlanArtifact,
        )

        bundle_dir = tmp_path / "bundle"
        bundle_dir.mkdir(parents=True, exist_ok=True)
        models = GeometryIntakeFixtureBuilder.write_bundle(bundle_dir)
        service = GeometryIntakeService()
        report = service.run(
            case_id=GeometryIntakeFixtureBuilder.CASE_ID,
            project_id=GeometryIntakeFixtureBuilder.PROJECT_ID,
            geometry_id=GeometryIntakeFixtureBuilder.GEOMETRY_ID,
            case_status="domain_ready",
            bundle_path=bundle_dir,
        )

        store = ArtifactStore(tmp_path / "artifacts")
        store.save_geometry_semantics(GeometryIntakeFixtureBuilder.CASE_ID, models["geometry_semantics"])
        store.save_repair_plan(GeometryIntakeFixtureBuilder.CASE_ID, models["repair_plan"])
        store.save_mesh_strategy(GeometryIntakeFixtureBuilder.CASE_ID, models["mesh_strategy"])
        store.save_bc_strategy(GeometryIntakeFixtureBuilder.CASE_ID, models["bc_strategy"])
        store.save_initial_field_priors(GeometryIntakeFixtureBuilder.CASE_ID, models["initial_field_priors"])
        store.save_geometry_intake_report(GeometryIntakeFixtureBuilder.CASE_ID, report)

        assert store.load_geometry_semantics(GeometryIntakeFixtureBuilder.CASE_ID, GeometrySemanticsArtifact) is not None
        assert store.load_repair_plan(GeometryIntakeFixtureBuilder.CASE_ID, RepairPlanArtifact) is not None
        assert store.load_mesh_strategy(GeometryIntakeFixtureBuilder.CASE_ID, MeshStrategyArtifact) is not None
        assert store.load_bc_strategy(GeometryIntakeFixtureBuilder.CASE_ID, BCStrategyArtifact) is not None
        assert store.load_initial_field_priors(GeometryIntakeFixtureBuilder.CASE_ID, InitialFieldPriorsArtifact) is not None

        loaded_report = store.load_geometry_intake_report(
            GeometryIntakeFixtureBuilder.CASE_ID,
            GeometryIntakeReport,
        )
        assert loaded_report is not None
        assert loaded_report.can_proceed is True


class TestGeometryIntakeGovernance:
    """Enum and governance coverage for the new intake step."""

    def test_geometry_intake_artifact_and_event_types_exist(self):
        from core.domain.enums import ArtifactType, EventType
        from core.persistence.governance import STEP_EVENT_MAPPING

        assert ArtifactType.GEOMETRY_SEMANTICS.value == "geometry_semantics"
        assert ArtifactType.REPAIR_PLAN.value == "repair_plan"
        assert ArtifactType.BC_STRATEGY.value == "bc_strategy"
        assert ArtifactType.MESH_STRATEGY.value == "mesh_strategy"
        assert ArtifactType.INITIAL_FIELD_PRIORS.value == "initial_field_priors"
        assert ArtifactType.GEOMETRY_INTAKE_REPORT.value == "geometry_intake_report"

        assert EventType.GEOMETRY_INTAKE_STARTED.value == "geometry_intake_started"
        assert EventType.GEOMETRY_INTAKE_COMPLETED.value == "geometry_intake_completed"
        assert EventType.GEOMETRY_INTAKE_FAILED.value == "geometry_intake_failed"

        mapping = STEP_EVENT_MAPPING["geometry_intake"]
        assert mapping["started"] == EventType.GEOMETRY_INTAKE_STARTED
        assert mapping["completed"] == EventType.GEOMETRY_INTAKE_COMPLETED
        assert mapping["failed"] == EventType.GEOMETRY_INTAKE_FAILED
