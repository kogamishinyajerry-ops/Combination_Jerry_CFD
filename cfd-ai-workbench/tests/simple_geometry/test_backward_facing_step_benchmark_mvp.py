"""Targeted tests for the paper-aligned backward-facing-step benchmark case."""

from __future__ import annotations

import json
from pathlib import Path

from services.foam_case_generator.writers.block_mesh import BlockMeshDictWriter
from services.geometry_intake import (
    BCStrategyArtifact,
    BoundaryConditionMapping,
    BoundaryRole,
    GeometrySemanticsArtifact,
    GeometrySemanticTag,
    SemanticComponent,
    SemanticSummary,
)
from services.simple_geometry.backward_facing_step_benchmark_mvp import (
    BackwardFacingStepBenchmarkMVPService,
)


def _write_minimal_bundle(bundle_dir: Path) -> None:
    metadata = {
        "simple_geometry": {
            "fixture_type": "backward_facing_step_benchmark",
            "upstream_length_m": 0.2,
            "downstream_length_m": 0.24,
            "inlet_channel_height_m": 0.0052,
            "step_height_m": 0.0049,
            "total_channel_height_m": 0.0101,
            "spanwise_width_m": 0.001,
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
                "front_and_back": "frontAndBack",
            },
            "block_mesh": {
                "generator": "blockMesh",
                "cross_section_model": "backward_facing_step_3block_benchmark_proxy_2d",
                "upstream_cells": 56,
                "downstream_cells": 120,
                "lower_channel_cells": 28,
                "upper_channel_cells": 24,
                "spanwise_cells": 1,
                "planar_2d_proxy": True,
            },
        }
    }
    semantics = GeometrySemanticsArtifact(
        case_id=7106,
        project_id=7106,
        geometry_id="backward-facing-step-armaly1983-re100",
        primary_flow_axis="x",
        metadata=metadata,
        components=[
            SemanticComponent(
                component_id="bfs-benchmark-inlet",
                label="inlet",
                tags=[GeometrySemanticTag.INLET],
                confidence=0.99,
                cfd_relevant=True,
            )
        ],
        summary=SemanticSummary(total_components=1, cfd_relevant_components=1, by_tag={"inlet": 1}),
    )
    bc_strategy = BCStrategyArtifact(
        case_id=7106,
        project_id=7106,
        geometry_id="backward-facing-step-armaly1983-re100",
        metadata=metadata,
        strategy_name="backward_facing_step_benchmark_internal_flow_v1",
        boundary_conditions=[
            BoundaryConditionMapping(
                boundary_id="inlet-bc",
                boundary_name="inlet",
                boundary_role=BoundaryRole.INLET,
                target_component_ids=["bfs-benchmark-inlet"],
                semantic_tags=[GeometrySemanticTag.INLET],
                condition_type="velocity_inlet",
                confidence=0.99,
            ),
            BoundaryConditionMapping(
                boundary_id="outlet-bc",
                boundary_name="outlet",
                boundary_role=BoundaryRole.OUTLET,
                target_component_ids=["bfs-benchmark-outlet"],
                semantic_tags=[GeometrySemanticTag.OUTLET],
                condition_type="pressure_outlet",
                confidence=0.99,
            ),
            BoundaryConditionMapping(
                boundary_id="wall-bc",
                boundary_name="walls",
                boundary_role=BoundaryRole.WALL,
                target_component_ids=["bfs-benchmark-wall"],
                semantic_tags=[GeometrySemanticTag.WALL],
                condition_type="no_slip_wall",
                confidence=0.98,
            ),
        ],
    )
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / "geometry_semantics.json").write_text(semantics.model_dump_json(indent=2), encoding="utf-8")
    (bundle_dir / "bc_strategy.json").write_text(bc_strategy.model_dump_json(indent=2), encoding="utf-8")


def test_benchmark_runtime_inputs_add_empty_front_and_back(tmp_path: Path) -> None:
    bundle_dir = tmp_path / "bundle"
    _write_minimal_bundle(bundle_dir)

    service = BackwardFacingStepBenchmarkMVPService(repo_root=tmp_path)
    runtime_inputs = service._write_runtime_inputs(
        bundle_dir=bundle_dir,
        project_id=7106,
        case_id=7106,
    )
    patch_map = json.loads(runtime_inputs["patch_map"].read_text(encoding="utf-8"))

    empty_patches = [
        patch
        for patch in patch_map["patches"]
        if patch["patch_name"] == "frontAndBack" and patch["patch_type"] == "empty"
    ]
    assert len(empty_patches) == 1
    assert patch_map["metadata"]["benchmark_case"] is True


def test_benchmark_blockmesh_emits_empty_front_back_patch() -> None:
    writer = BlockMeshDictWriter()
    text = writer._generate_block_mesh_content(
        {
            "fixture_type": "backward_facing_step_benchmark",
            "upstream_length_m": 0.2,
            "downstream_length_m": 0.24,
            "inlet_channel_height_m": 0.0052,
            "step_height_m": 0.0049,
            "spanwise_width_m": 0.001,
            "patch_names": {
                "inlet": "inlet",
                "outlet": "outlet",
                "wall": "walls",
                "front_and_back": "frontAndBack",
            },
            "block_mesh": {
                "upstream_cells": 56,
                "downstream_cells": 120,
                "lower_channel_cells": 28,
                "upper_channel_cells": 24,
                "spanwise_cells": 1,
                "planar_2d_proxy": True,
            },
        }
    )

    assert "frontAndBack" in text
    assert "type empty;" in text
    assert "walls" in text
