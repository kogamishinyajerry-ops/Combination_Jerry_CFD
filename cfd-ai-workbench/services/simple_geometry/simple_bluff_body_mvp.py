"""Simple bluff-body MVP orchestration using the reusable external-flow path."""

from __future__ import annotations

from .external_flow_mvp import SimpleExternalFlowMVPService
from .schemas import SimpleBluffBodyMVPReport


class SimpleBluffBodyMVPService(SimpleExternalFlowMVPService):
    """Run the simple bluff-body external-flow MVP demo end-to-end."""

    fixture_name = "simple_bluff_body"
    report_model = SimpleBluffBodyMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Simple Bluff Body MVP"
    report_filename = "simple_bluff_body_mvp_report.json"
    default_end_time = 1400
    default_write_interval = 200
    default_max_iterations = 1400

    def _report_notes(self) -> list[str]:
        return [
            "Simple bluff-body MVP uses a structured 2D square-cylinder blockMesh proxy inside a runtime-owned outer box.",
            "Geometry bundle stayed canonical while the runtime harness added inlet/outlet/symmetry/empty domain boundaries downstream.",
        ]

