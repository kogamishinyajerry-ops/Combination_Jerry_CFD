"""Phase 1 minimum-runnable lid-driven-cavity benchmark orchestration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.storage.paths import PathManager

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import LidDrivenCavityBenchmarkMVPReport


class LidDrivenCavityBenchmarkMVPService(SimpleInternalFlowMVPService):
    """Run the Phase 1 lid-driven-cavity benchmark case end-to-end."""

    fixture_name = "lid_driven_cavity_benchmark"
    report_model = LidDrivenCavityBenchmarkMVPReport
    default_project_name = "Paper Reproduction Benchmark"
    default_case_name = "Lid-Driven Cavity Benchmark (Re=1000, laminar Phase 1)"
    report_filename = "lid_driven_cavity_benchmark_mvp_report.json"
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
        front_back_patch_type = (
            (simple_geometry.get("runtime_hints", {}) or {}).get("front_back_patch_type", "empty")
        )
        patch_map["patches"].append(
            {
                "patch_name": front_back_name,
                "patch_type": front_back_patch_type,
                "candidate_type": "planar_empty_patch",
                "confidence": 1.0,
                "notes": "Closed cavity Phase 1 adds runtime-owned empty front/back patches for a planar 2D benchmark proxy.",
            }
        )
        patch_map.setdefault("metadata", {})["benchmark_case"] = True
        patch_map["metadata"]["benchmark_reference_id"] = "lid_driven_cavity"
        patch_map["metadata"]["closed_cavity"] = True
        patch_map_path.write_text(json.dumps(patch_map, indent=2), encoding="utf-8")
        return runtime_inputs

    def _build_user_overrides(self, bundle_dir: Path) -> dict[str, Any]:
        simple_geometry = self._load_simple_geometry_metadata(bundle_dir)
        runtime_hints = simple_geometry.get("runtime_hints", {}) or {}
        lid_velocity = float(runtime_hints.get("lid_velocity_m_s", 1.0))
        kinematic_viscosity = float(runtime_hints.get("kinematic_viscosity_m2_s", 0.001))
        density = float(runtime_hints.get("density_kg_m3", 1.0))

        return {
            "turbulence_model": runtime_hints.get("turbulence_model_hint", "laminar"),
            "lid_velocity": lid_velocity,
            "runtime_settings": self._runtime_settings_overrides(),
            "numerical_settings": self._numerical_settings_overrides(),
            "physical_properties": {
                "fluid_name": "user_defined",
                "density": density,
                "kinematic_viscosity": kinematic_viscosity,
                "notes": "Phase 1 lid-driven-cavity benchmark uses normalized Re=1000 laminar properties (U_lid=1, L=1, nu=0.001).",
            },
        }

    def _load_simple_geometry_metadata(self, bundle_dir: Path) -> dict[str, Any]:
        payload = json.loads((bundle_dir / "geometry_semantics.json").read_text(encoding="utf-8"))
        return payload.get("metadata", {}).get("simple_geometry", {})

    def _report_notes(self) -> list[str]:
        return [
            "Lid-driven-cavity benchmark Phase 1 is a closed cavity with a moving lid and no inlet/outlet pair.",
            "This run is intentionally limited to a minimum runnable laminar Re=1000 benchmark-oriented proxy, not full validation closure.",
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
                "U": 0.5,
                "k": 0.5,
                "epsilon": 0.5,
            },
            "max_iterations": int(self.default_max_iterations),
            "notes": "Conservative laminar numerics profile for the minimum-runnable lid-driven-cavity benchmark.",
        }
