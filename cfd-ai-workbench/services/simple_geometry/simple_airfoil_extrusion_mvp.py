"""Simple airfoil-extrusion MVP orchestration using the reusable external-flow path."""

from __future__ import annotations

from .external_flow_mvp import SimpleExternalFlowMVPService
from .schemas import SimpleAirfoilExtrusionMVPReport


class SimpleAirfoilExtrusionMVPService(SimpleExternalFlowMVPService):
    """Run the simple airfoil-extrusion external-flow MVP demo end-to-end."""

    fixture_name = "simple_airfoil_extrusion"
    report_model = SimpleAirfoilExtrusionMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Simple Airfoil Extrusion MVP"
    report_filename = "simple_airfoil_extrusion_mvp_report.json"
    default_end_time = 1600
    default_write_interval = 200
    default_max_iterations = 1600

    def _report_notes(self) -> list[str]:
        return [
            "Simple airfoil-extrusion MVP uses a structured 2D thin-plate proxy inside a runtime-owned outer box.",
            "Geometry bundle stayed canonical while the runtime harness added inlet/outlet/symmetry/empty domain boundaries downstream.",
        ]

