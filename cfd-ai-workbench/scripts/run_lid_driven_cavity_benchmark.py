#!/usr/bin/env python3
"""Run the Phase 1 minimum-runnable lid-driven-cavity benchmark case end-to-end."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sys


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.geometry_intake import (  # noqa: E402
    BCStrategyArtifact,
    BoundaryConditionMapping,
    BoundaryRole,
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
from services.simple_geometry import LidDrivenCavityBenchmarkMVPService  # noqa: E402


FIXTURE_NAME = "lid_driven_cavity_benchmark"
DEFAULT_CASE_ID = 7201
DEFAULT_PROJECT_ID = 7201
DEFAULT_GEOMETRY_ID = "lid-driven-cavity-re1000-phase1"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Phase 1 minimum-runnable lid-driven-cavity benchmark case.",
    )
    parser.add_argument(
        "--bundle-path",
        default=None,
        help="Optional existing bundle path. If omitted, a local Phase 1 benchmark bootstrap bundle is written under the output root.",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Run output root. Defaults to workspace/paper_reproduction/lid_driven_cavity/<timestamp>/.",
    )
    parser.add_argument(
        "--container-name",
        default="cfd-openfoam",
        help="OpenFOAM Docker container name.",
    )
    return parser


def _default_output_root() -> Path:
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return REPO_ROOT / "workspace" / "paper_reproduction" / "lid_driven_cavity" / timestamp


def _bootstrap_bundle(bundle_dir: Path) -> Path:
    metadata = {
        "simple_geometry": {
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
                "validation_scope": "runnable_only_not_profile_validated",
            },
        },
        "schema_version": "geometry-intelligence/v1",
    }
    bundle_dir.mkdir(parents=True, exist_ok=True)

    geometry_semantics = GeometrySemanticsArtifact(
        case_id=DEFAULT_CASE_ID,
        project_id=DEFAULT_PROJECT_ID,
        geometry_id=DEFAULT_GEOMETRY_ID,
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
    )
    repair_plan = RepairPlanArtifact(
        case_id=DEFAULT_CASE_ID,
        project_id=DEFAULT_PROJECT_ID,
        geometry_id=DEFAULT_GEOMETRY_ID,
        metadata=metadata,
        actions=[],
        can_auto_execute=False,
        risk_notes=[
            "Phase 1 cavity bundle is a runtime-local benchmark bootstrap bundle, not the long-term producer-owned canonical fixture.",
        ],
    )
    mesh_strategy = MeshStrategyArtifact(
        case_id=DEFAULT_CASE_ID,
        project_id=DEFAULT_PROJECT_ID,
        geometry_id=DEFAULT_GEOMETRY_ID,
        metadata=metadata,
        global_strategy="lid_driven_cavity_blockmesh_v1",
        surface_layer_policy="none_for_planar_cavity_phase1",
        assumptions=[
            "Lid-driven cavity Phase 1 uses a single structured square blockMesh cavity with a planar 2D proxy.",
        ],
    )
    bc_strategy = BCStrategyArtifact(
        case_id=DEFAULT_CASE_ID,
        project_id=DEFAULT_PROJECT_ID,
        geometry_id=DEFAULT_GEOMETRY_ID,
        metadata=metadata,
        strategy_name="lid_driven_cavity_internal_flow_v1",
        boundary_conditions=[
            BoundaryConditionMapping(
                boundary_id="cavity-lid-bc",
                boundary_name="lid",
                boundary_role=BoundaryRole.WALL,
                target_component_ids=["cavity-lid"],
                semantic_tags=[GeometrySemanticTag.WALL],
                condition_type="moving_wall_velocity",
                confidence=0.99,
            ),
            BoundaryConditionMapping(
                boundary_id="cavity-bottom-bc",
                boundary_name="bottomWall",
                boundary_role=BoundaryRole.WALL,
                target_component_ids=["cavity-bottom"],
                semantic_tags=[GeometrySemanticTag.WALL],
                condition_type="no_slip_wall",
                confidence=0.99,
            ),
            BoundaryConditionMapping(
                boundary_id="cavity-left-bc",
                boundary_name="leftWall",
                boundary_role=BoundaryRole.WALL,
                target_component_ids=["cavity-left"],
                semantic_tags=[GeometrySemanticTag.WALL],
                condition_type="no_slip_wall",
                confidence=0.99,
            ),
            BoundaryConditionMapping(
                boundary_id="cavity-right-bc",
                boundary_name="rightWall",
                boundary_role=BoundaryRole.WALL,
                target_component_ids=["cavity-right"],
                semantic_tags=[GeometrySemanticTag.WALL],
                condition_type="no_slip_wall",
                confidence=0.99,
            ),
        ],
        assumptions=[
            "Closed cavity benchmark intentionally has no inlet/outlet pair; the top boundary is a moving wall.",
        ],
    )
    initial_field_priors = InitialFieldPriorsArtifact(
        case_id=DEFAULT_CASE_ID,
        project_id=DEFAULT_PROJECT_ID,
        geometry_id=DEFAULT_GEOMETRY_ID,
        metadata=metadata,
        priors=[
            InitialFieldPrior(
                prior_id="cavity-U",
                field_name="U",
                distribution=InitialFieldDistribution.UNIFORM_VECTOR,
                region_selector="internalField",
                vector_value=[0.0, 0.0, 0.0],
                rationale="Phase 1 cavity starts from rest; the lid drives the recirculation through boundary motion.",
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
        assumptions=[
            "Closed cavity Phase 1 uses a quiescent internal field and applies motion only at the lid boundary.",
        ],
    )

    for filename, model in (
        ("geometry_semantics.json", geometry_semantics),
        ("repair_plan.json", repair_plan),
        ("mesh_strategy.json", mesh_strategy),
        ("bc_strategy.json", bc_strategy),
        ("initial_field_priors.json", initial_field_priors),
    ):
        (bundle_dir / filename).write_text(model.model_dump_json(indent=2), encoding="utf-8")
    return bundle_dir


def main() -> int:
    args = _build_parser().parse_args()
    output_root = Path(args.output_root).expanduser().resolve() if args.output_root else _default_output_root()
    output_root.mkdir(parents=True, exist_ok=True)
    bundle_dir = (
        Path(args.bundle_path).expanduser().resolve()
        if args.bundle_path
        else _bootstrap_bundle(output_root / "bundle")
    )

    service = LidDrivenCavityBenchmarkMVPService(
        repo_root=REPO_ROOT,
        container_name=args.container_name,
    )
    report = service.run(
        bundle_path=bundle_dir,
        db_path=output_root / "lid_driven_cavity_benchmark.db",
    )
    print(report.report_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
