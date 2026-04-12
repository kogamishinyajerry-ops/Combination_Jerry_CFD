"""Nozzle MVP orchestration using the reusable internal-flow path."""

from __future__ import annotations

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import NozzleMVPReport


class NozzleMVPService(SimpleInternalFlowMVPService):
    """Run the nozzle MVP demo end-to-end."""

    fixture_name = "nozzle"
    report_model = NozzleMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Nozzle MVP"
    report_filename = "nozzle_mvp_report.json"
    default_end_time = 1200
    default_write_interval = 200
    default_max_iterations = 1200

    def _report_notes(self) -> list[str]:
        return [
            "Nozzle MVP run uses a structured tapered blockMesh rectangular proxy for a deterministic third demo.",
            "Geometry bundle remained canonical across producer export, intake, planning, runtime generation, and nozzle-flow execution.",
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
                "U": 0.45,
                "k": 0.45,
                "epsilon": 0.45,
            },
            "max_iterations": int(self.default_max_iterations),
            "notes": "Conservative numerics profile for nozzle MVP stabilization.",
        }
