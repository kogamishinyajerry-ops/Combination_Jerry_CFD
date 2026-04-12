"""Streamlit components package."""

from .case_generator_summary import (
    render_boundary_mapping,
    render_case_generation_summary,
    render_case_generator_section,
    render_case_plan_summary,
    render_solver_readiness,
)
from .domain_summary import render_boundary_candidates, render_domain_section, render_domain_summary, render_region_map
from .healing_summary import render_healing_actions, render_healing_section, render_healing_summary
from .issue_table import render_issue_table
from .mesh_summary import render_mesh_quality, render_mesh_section, render_mesh_summary, render_patch_map
from .quality_summary import render_quality_summary
from .runner_summary import (
    render_residual_summary,
    render_run_session,
    render_runner_section,
    render_runtime_status,
)
from .reviewer_summary import (
    render_final_outcome,
    render_patch_records,
    render_review_report,
    render_reviewer_section,
    render_retry_decision,
)
from .paraview_client import (
    ParaViewWebClient,
    render_paraview_embed,
    render_3d_viewer_fallback,
    render_static_results_viewer,
    get_available_results,
    render_results_selector,
)
from .residual_monitor import (
    ResidualData,
    ResidualMonitor,
    render_residual_gauge,
    render_residual_history_chart,
    render_live_residual_monitor,
    create_residual_csv_export,
)

__all__ = [
    # Existing
    "render_boundary_candidates",
    "render_boundary_mapping",
    "render_case_generation_summary",
    "render_case_generator_section",
    "render_case_plan_summary",
    "render_domain_section",
    "render_domain_summary",
    "render_healing_actions",
    "render_healing_section",
    "render_healing_summary",
    "render_issue_table",
    "render_mesh_quality",
    "render_mesh_section",
    "render_mesh_summary",
    "render_patch_map",
    "render_quality_summary",
    "render_region_map",
    "render_solver_readiness",
    "render_residual_summary",
    "render_run_session",
    "render_runner_section",
    "render_runtime_status",
    "render_final_outcome",
    "render_patch_records",
    "render_review_report",
    "render_reviewer_section",
    "render_retry_decision",
    # ParaView
    "ParaViewWebClient",
    "render_paraview_embed",
    "render_3d_viewer_fallback",
    "render_static_results_viewer",
    "get_available_results",
    "render_results_selector",
    # Residual Monitor
    "ResidualData",
    "ResidualMonitor",
    "render_residual_gauge",
    "render_residual_history_chart",
    "render_live_residual_monitor",
    "create_residual_csv_export",
]
