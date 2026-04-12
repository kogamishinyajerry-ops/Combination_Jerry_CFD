"""Backward-facing-step MVP orchestration using the reusable internal-flow path."""

from __future__ import annotations

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import BackwardFacingStepMVPReport


class BackwardFacingStepMVPService(SimpleInternalFlowMVPService):
    """Run the backward-facing-step MVP demo end-to-end."""

    fixture_name = "backward_facing_step"
    report_model = BackwardFacingStepMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Backward Facing Step MVP"
    report_filename = "backward_facing_step_mvp_report.json"
    default_end_time = 1800
    default_write_interval = 300
    default_max_iterations = 1800

    def _report_notes(self) -> list[str]:
        return [
            "Backward-facing-step MVP run uses a structured three-block sudden-expansion proxy for a deterministic internal-flow demo.",
            "Geometry bundle remained canonical across producer export, intake, planning, runtime generation, and backward-facing-step execution.",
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
            "notes": "Conservative numerics profile for backward-facing-step MVP stabilization.",
        }
