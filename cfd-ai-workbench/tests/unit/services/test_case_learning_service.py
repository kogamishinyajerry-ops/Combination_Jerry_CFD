from __future__ import annotations

import json
from pathlib import Path

from services.case_learning import CaseLearningLoopService


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_build_entry_from_runtime_report_primary_artifact(tmp_path: Path) -> None:
    bundle_dir = tmp_path / "bundle"
    case_plan_path = tmp_path / "artifacts" / "case_generation" / "case_plan.json"
    runtime_report_path = tmp_path / "artifacts" / "demo" / "simple_airfoil_extrusion_mvp_report.json"

    _write_json(
        bundle_dir / "bc_strategy.json",
        {
            "boundary_conditions": [
                {
                    "boundary_name": "walls",
                    "boundary_role": "wall",
                    "condition_type": "no_slip_wall",
                }
            ],
            "assumptions": [
                "Runtime harness owns the external-domain box and downstream non-body patches."
            ],
        },
    )
    _write_json(
        bundle_dir / "mesh_strategy.json",
        {
            "global_strategy": "simple_airfoil_extrusion_blockmesh_v1",
            "assumptions": ["Structured proxy mesh is acceptable for the MVP learning loop."],
            "metadata": {
                "fixture_notes": [
                    "Simple airfoil-extrusion MVP uses a structured 2D thin-plate proxy mesh."
                ],
                "simple_geometry": {
                    "block_mesh": {
                        "generator": "blockMesh",
                        "planar_2d_proxy": True,
                        "upstream_cells": 28,
                        "chord_cells": 16,
                        "downstream_cells": 56,
                        "outer_cross_stream_cells": 18,
                        "body_cross_stream_cells": 6,
                        "spanwise_cells": 1,
                    }
                },
            },
        },
    )
    _write_json(bundle_dir / "geometry_semantics.json", {"metadata": {"simple_geometry": {"fixture_type": "simple_airfoil_extrusion"}}})
    _write_json(
        case_plan_path,
        {
            "case_type": "external_flow_steady",
            "solver": "simpleFoam",
            "turbulence_model": "laminar",
            "boundary_conditions": [
                {"patch_name": "walls", "role": "wall", "source_candidate_type": "no_slip_wall", "notes": "Imported wall BC."},
                {"patch_name": "inlet", "role": "inlet", "source_candidate_type": "runtime_domain_policy", "notes": "Runtime-owned inlet."},
                {"patch_name": "outlet", "role": "outlet", "source_candidate_type": "runtime_domain_policy", "notes": "Runtime-owned outlet."},
                {"patch_name": "symmetryTop", "role": "symmetry", "source_candidate_type": "runtime_domain_policy", "notes": "Runtime-owned symmetry."},
                {"patch_name": "frontAndBack", "role": "empty", "source_candidate_type": "runtime_domain_policy", "notes": "Runtime-owned empty boundary."},
            ],
        },
    )
    _write_json(
        runtime_report_path,
        {
            "fixture_name": "simple_airfoil_extrusion",
            "case_id": 7005,
            "project_id": 7005,
            "geometry_id": "simple-airfoil-extrusion-mvp",
            "bundle_path": str(bundle_dir),
            "generated_case_path": str(tmp_path / "openfoam_case"),
            "report_path": str(runtime_report_path),
            "planning_artifacts": {"case_plan": str(case_plan_path)},
            "runtime_artifacts": {},
            "solver": {
                "solver_name": "simpleFoam",
                "duration_seconds": 10.94,
                "residual_summary": {
                    "convergence_hint": "converged",
                    "all_fields_converged": True,
                    "total_iterations": 840,
                },
            },
            "qa_summary": {
                "preflight_passed": True,
                "mesh_validation_passed": True,
                "physics_can_proceed": True,
            },
            "warnings": [
                "Outer-domain inlet/outlet/symmetry/empty patches are synthesized by the runtime harness for the external-flow MVP.",
            ],
            "notes": [
                "Simple airfoil-extrusion MVP uses a structured 2D thin-plate proxy inside a runtime-owned outer box.",
            ],
        },
    )

    entry = CaseLearningLoopService(
        repo_root=tmp_path,
        knowledge_base_root=tmp_path / "knowledge_base",
    ).build_entry_from_artifacts(case_summary_path=runtime_report_path)

    assert entry.entry_id == "simple_airfoil_extrusion_learning_entry"
    assert entry.geometry_family == "simple_airfoil_extrusion"
    assert entry.flow_domain == "external_flow"
    assert entry.flow_regime == "laminar"
    assert set(entry.bc_pattern.boundary_roles) == {"empty", "inlet", "outlet", "symmetry", "wall"}
    assert "runtime_domain_policy" in entry.bc_pattern.condition_types
    assert entry.bc_pattern.special_runtime_patches == ["empty_planar_proxy"]
    assert entry.numerics_summary.turbulence_model == "laminar"
    assert entry.eligibility.value == "eligible"
    assert entry.evidence_links["case_plan"] == str(case_plan_path)
    assert entry.metadata["primary_artifact_kind"] == "runtime_report"
