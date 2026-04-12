"""Straight-pipe MVP orchestration using the reusable internal-flow path."""

from __future__ import annotations

from .internal_flow_mvp import SimpleInternalFlowMVPService
from .schemas import StraightPipeMVPReport


class StraightPipeMVPService(SimpleInternalFlowMVPService):
    """Run the straight-pipe MVP demo end-to-end."""

    fixture_name = "straight_pipe"
    report_model = StraightPipeMVPReport
    default_project_name = "Simple Geometry MVP"
    default_case_name = "Straight Pipe MVP"
    report_filename = "straight_pipe_mvp_report.json"
    default_end_time = 150
    default_write_interval = 150
    default_max_iterations = 150

    def _report_notes(self) -> list[str]:
        return [
            "Straight-pipe MVP run uses a structured blockMesh rectangular proxy for a deterministic first demo.",
            "Geometry bundle remained canonical across producer export, intake, planning, and runtime generation.",
        ]
