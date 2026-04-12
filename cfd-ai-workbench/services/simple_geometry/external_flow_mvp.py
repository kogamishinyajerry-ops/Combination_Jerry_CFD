"""Reusable simple external-flow MVP orchestration using existing harness services."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from core.storage.paths import PathManager
from services.geometry_intake import BCStrategyArtifact, BoundaryRole, InitialFieldPriorsArtifact

from .internal_flow_mvp import SimpleInternalFlowMVPService


class SimpleExternalFlowMVPService(SimpleInternalFlowMVPService):
    """Parameterized simple-geometry external-flow MVP orchestration."""

    fixture_name = "simple_external_flow"
    default_case_name = "Simple External Flow MVP"
    report_filename = "simple_external_flow_mvp_report.json"
    default_end_time = 800
    default_write_interval = 200
    default_max_iterations = 800

    def _write_runtime_inputs(
        self,
        *,
        bundle_dir: Path,
        project_id: int,
        case_id: int,
    ) -> dict[str, Path]:
        case_dir = PathManager(self.repo_root).get_case_dir(project_id, case_id)
        runtime_dir = case_dir / "artifacts" / "runtime_inputs"
        runtime_dir.mkdir(parents=True, exist_ok=True)

        bc_strategy = BCStrategyArtifact.model_validate_json(
            (bundle_dir / "bc_strategy.json").read_text(encoding="utf-8")
        )
        simple_geometry = self._load_simple_geometry_metadata(bundle_dir)
        patch_names = simple_geometry.get("patch_names", {})
        runtime_patch_names = self._runtime_outer_patch_names()

        wall_mapping = next(
            (
                boundary
                for boundary in bc_strategy.boundary_conditions
                if boundary.boundary_role == BoundaryRole.WALL
            ),
            None,
        )
        wall_patch_name = (
            wall_mapping.boundary_name
            if wall_mapping is not None
            else patch_names.get("wall", "walls")
        )
        wall_confidence = wall_mapping.confidence if wall_mapping is not None else 0.99
        wall_notes = "; ".join(wall_mapping.notes) if wall_mapping is not None else ""

        patch_map = {
            "case_id": case_id,
            "patches": [
                {
                    "patch_name": runtime_patch_names["inlet"],
                    "patch_type": "inlet",
                    "candidate_type": "runtime_domain_policy",
                    "confidence": 1.0,
                    "notes": "Runtime-owned outer-domain inlet for simple external-flow MVP.",
                },
                {
                    "patch_name": runtime_patch_names["outlet"],
                    "patch_type": "outlet",
                    "candidate_type": "runtime_domain_policy",
                    "confidence": 1.0,
                    "notes": "Runtime-owned outer-domain outlet for simple external-flow MVP.",
                },
                {
                    "patch_name": runtime_patch_names["symmetry_top"],
                    "patch_type": "symmetry",
                    "candidate_type": "runtime_domain_policy",
                    "confidence": 1.0,
                    "notes": "Runtime-owned symmetry ceiling for simple external-flow MVP.",
                },
                {
                    "patch_name": runtime_patch_names["symmetry_bottom"],
                    "patch_type": "symmetry",
                    "candidate_type": "runtime_domain_policy",
                    "confidence": 1.0,
                    "notes": "Runtime-owned symmetry floor for simple external-flow MVP.",
                },
                {
                    "patch_name": runtime_patch_names["front_and_back"],
                    "patch_type": "empty",
                    "candidate_type": "runtime_domain_policy",
                    "confidence": 1.0,
                    "notes": "Runtime-owned 2D empty spanwise patches for simple external-flow MVP.",
                },
                {
                    "patch_name": wall_patch_name,
                    "patch_type": "wall",
                    "candidate_type": (
                        wall_mapping.condition_type if wall_mapping is not None else "no_slip_wall"
                    ),
                    "confidence": wall_confidence,
                    "notes": wall_notes or "Imported body wall patch from external-flow bc_strategy.",
                },
            ],
            "metadata": {
                "source": f"{self.fixture_name}_mvp_demo",
                "bundle_path": str(bundle_dir),
                "outer_domain_owner": "runtime_harness",
            },
        }
        mesh_readiness = {
            "summary": {
                "readiness": {
                    "mesh_ready": True,
                    "warnings": [
                        "Outer-domain inlet/outlet/symmetry/empty patches are synthesized by the runtime harness for the external-flow MVP."
                    ],
                    "recommended_builder": "blockMesh",
                }
            },
            "metadata": {
                "source": f"{self.fixture_name}_mvp_demo",
            },
        }

        patch_map_path = runtime_dir / "patch_map.json"
        mesh_readiness_path = runtime_dir / "mesh_readiness.json"
        patch_map_path.write_text(json.dumps(patch_map, indent=2), encoding="utf-8")
        mesh_readiness_path.write_text(json.dumps(mesh_readiness, indent=2), encoding="utf-8")

        return {
            "patch_map": patch_map_path,
            "mesh_readiness": mesh_readiness_path,
        }

    def _build_user_overrides(self, bundle_dir: Path) -> dict[str, Any]:
        priors = InitialFieldPriorsArtifact.model_validate_json(
            (bundle_dir / "initial_field_priors.json").read_text(encoding="utf-8")
        )
        runtime_hints = self._load_simple_geometry_metadata(bundle_dir).get("runtime_hints", {})

        freestream_speed = 1.0
        for prior in priors.priors:
            if prior.field_name == "U" and prior.vector_value:
                freestream_speed = math.sqrt(sum(value * value for value in prior.vector_value))
                break

        return {
            "case_type": "external_flow_steady",
            "turbulence_model": runtime_hints.get("turbulence_model_hint", "laminar"),
            "inlet_velocity": freestream_speed,
            "outlet_pressure": float(runtime_hints.get("reference_pressure_pa", 0.0)),
            "runtime_settings": self._runtime_settings_overrides(),
            "numerical_settings": self._numerical_settings_overrides(),
        }

    def _load_simple_geometry_metadata(self, bundle_dir: Path) -> dict[str, Any]:
        semantics = json.loads((bundle_dir / "geometry_semantics.json").read_text(encoding="utf-8"))
        return semantics.get("metadata", {}).get("simple_geometry", {})

    def _runtime_outer_patch_names(self) -> dict[str, str]:
        return {
            "inlet": "inlet",
            "outlet": "outlet",
            "symmetry_top": "symmetryTop",
            "symmetry_bottom": "symmetryBottom",
            "front_and_back": "frontAndBack",
        }

    def _numerical_settings_overrides(self) -> dict[str, object]:
        return {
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
            "max_iterations": int(self.default_max_iterations),
            "notes": f"Conservative laminar external-flow numerics profile for the {self.fixture_name} MVP.",
        }

    def _report_notes(self) -> list[str]:
        return [
            f"{self.fixture_name} MVP run uses a structured outer-domain blockMesh proxy for a deterministic external-flow demo.",
            "Runtime harness owns inlet/outlet/symmetry/empty outer-domain patches while the upstream bundle owns the body-wall semantic contract.",
        ]
