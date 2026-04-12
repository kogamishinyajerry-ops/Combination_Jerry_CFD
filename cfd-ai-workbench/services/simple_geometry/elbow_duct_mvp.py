"""Elbow-duct MVP orchestration using the reusable internal-flow path."""

from __future__ import annotations

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import ElbowDuctMVPReport


class ElbowDuctMVPService(SimpleInternalFlowMVPService):
    """Run the elbow-duct MVP demo end-to-end."""

    fixture_name = "elbow_duct"
    report_model = ElbowDuctMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Elbow Duct MVP"
    report_filename = "elbow_duct_mvp_report.json"
    default_end_time = 2000
    default_write_interval = 400
    default_max_iterations = 2000

    def _report_notes(self) -> list[str]:
        return [
            "Elbow-duct MVP run uses a structured blockMesh L-shaped rectangular proxy for a deterministic second demo.",
            "Geometry bundle remained canonical across producer export, intake, planning, runtime generation, and elbow-flow execution.",
        ]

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
                "p": 0.2,
                "U": 0.4,
                "k": 0.4,
                "epsilon": 0.4,
            },
            "max_iterations": int(self.default_max_iterations),
            "notes": "Conservative numerics profile for elbow-duct MVP stabilization.",
        }
