"""Paper-aligned backward-facing-step benchmark orchestration."""

from __future__ import annotations

import json
from pathlib import Path

from core.storage.paths import PathManager

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import BackwardFacingStepBenchmarkMVPReport


class BackwardFacingStepBenchmarkMVPService(SimpleInternalFlowMVPService):
    """Run the paper-aligned backward-facing-step benchmark case end-to-end."""

    fixture_name = "backward_facing_step_benchmark"
    report_model = BackwardFacingStepBenchmarkMVPReport
    default_project_name = "Simple Geometry Benchmark"
    default_case_name = "Backward Facing Step Benchmark (Armaly 1983 Re=100)"
    report_filename = "backward_facing_step_benchmark_mvp_report.json"
    default_end_time = 2200
    default_write_interval = 200
    default_max_iterations = 2200

    def _write_runtime_inputs(
        self,
        *,
        bundle_dir: Path,
        project_id: int,
        case_id: int,
    ) -> dict[str, Path]:
        runtime_inputs = super()._write_runtime_inputs(
            bundle_dir=bundle_dir,
            project_id=project_id,
            case_id=case_id,
        )
        case_dir = PathManager(self.repo_root).get_case_dir(project_id, case_id)
        runtime_dir = case_dir / "artifacts" / "runtime_inputs"
        patch_map_path = runtime_dir / "patch_map.json"
        patch_map = json.loads(patch_map_path.read_text(encoding="utf-8"))

        simple_geometry = self._load_simple_geometry_metadata(bundle_dir)
        patch_names = simple_geometry.get("patch_names", {})
        front_back_name = patch_names.get("front_and_back", "frontAndBack")
        patch_map["patches"].append(
            {
                "patch_name": front_back_name,
                "patch_type": "empty",
                "candidate_type": "paper_aligned_planar_proxy",
                "confidence": 1.0,
                "notes": "Benchmark case adds empty front/back patches so the runtime path stays close to the paper's 2D laminar setup.",
            }
        )
        patch_map.setdefault("metadata", {})["benchmark_case"] = True
        patch_map["metadata"]["benchmark_reference_id"] = (
            simple_geometry.get("benchmark_alignment", {}) or {}
        ).get("reference_id", "armaly_1983_re100")
        patch_map_path.write_text(json.dumps(patch_map, indent=2), encoding="utf-8")
        return runtime_inputs

    def _load_simple_geometry_metadata(self, bundle_dir: Path) -> dict[str, object]:
        payload = json.loads((bundle_dir / "geometry_semantics.json").read_text(encoding="utf-8"))
        return payload.get("metadata", {}).get("simple_geometry", {})

    def _report_notes(self) -> list[str]:
        return [
            "Backward-facing-step benchmark run uses a paper-aligned laminar geometry target kept separate from the stage-demo BFS case.",
            "This case adds empty front/back runtime patches so the solver path behaves as a planar 2D proxy for benchmark-oriented validation work.",
        ]

    def _numerical_settings_overrides(self) -> dict[str, object]:
        return {
            "div_schemes_profile": "upwind",
            "grad_schemes_profile": "Gauss linear",
            "laplacian_profile": "Gauss linear corrected",
            "solver_tolerances": {
                "p": 1.0e-08,
                "U": 1.0e-08,
                "k": 1.0e-08,
                "epsilon": 1.0e-08,
            },
            "relaxation_factors": {
                "p": 0.2,
                "U": 0.35,
                "k": 0.35,
                "epsilon": 0.35,
            },
            "max_iterations": int(self.default_max_iterations),
            "notes": "Conservative laminar numerics profile for the paper-aligned BFS benchmark anchor.",
        }
