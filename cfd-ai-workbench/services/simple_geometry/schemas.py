"""Schemas for the simple-geometry MVP demo flow."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SimpleGeometryMVPReport(BaseModel):
    """Audit-friendly summary of a simple-geometry end-to-end MVP run."""

    fixture_name: str
    case_id: int
    project_id: int
    geometry_id: str
    bundle_path: str
    generated_case_path: str
    report_path: str
    started_at: datetime
    finished_at: datetime
    planning_artifacts: Dict[str, str] = Field(default_factory=dict)
    runtime_artifacts: Dict[str, str] = Field(default_factory=dict)
    blockmesh: Dict[str, Any] = Field(default_factory=dict)
    checkmesh: Dict[str, Any] = Field(default_factory=dict)
    solver: Dict[str, Any] = Field(default_factory=dict)
    qa_summary: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class StraightPipeMVPReport(SimpleGeometryMVPReport):
    """Backwards-compatible straight-pipe report schema."""

    fixture_name: str = "straight_pipe"


class ElbowDuctMVPReport(SimpleGeometryMVPReport):
    """Elbow-duct demo report schema."""

    fixture_name: str = "elbow_duct"


class NozzleMVPReport(SimpleGeometryMVPReport):
    """Nozzle demo report schema."""

    fixture_name: str = "nozzle"


class BackwardFacingStepMVPReport(SimpleGeometryMVPReport):
    """Backward-facing-step demo report schema."""

    fixture_name: str = "backward_facing_step"


class BackwardFacingStepBenchmarkMVPReport(SimpleGeometryMVPReport):
    """Paper-aligned backward-facing-step benchmark report schema."""

    fixture_name: str = "backward_facing_step_benchmark"


class LidDrivenCavityBenchmarkMVPReport(SimpleGeometryMVPReport):
    """Phase 1 minimum-runnable lid-driven-cavity benchmark report schema."""

    fixture_name: str = "lid_driven_cavity_benchmark"


class SimpleBluffBodyMVPReport(SimpleGeometryMVPReport):
    """Simple bluff-body external-flow demo report schema."""

    fixture_name: str = "simple_bluff_body"


class SimpleAirfoilExtrusionMVPReport(SimpleGeometryMVPReport):
    """Simple airfoil-extrusion external-flow demo report schema."""

    fixture_name: str = "simple_airfoil_extrusion"


class SimpleGeometryRegressionFixtureResult(BaseModel):
    """Per-fixture result for the cross-repo simple-geometry regression lane."""

    fixture_name: str
    bundle_path: str
    bundle_files_present: Dict[str, bool] = Field(default_factory=dict)
    bundle_files_complete: bool = False
    intake_report_path: Optional[str] = None
    intake_succeeded: bool = False
    case_generation_report_path: Optional[str] = None
    case_generation_succeeded: bool = False
    generated_case_path: Optional[str] = None
    demo_report_path: Optional[str] = None
    demo_report_exists: bool = False
    preflight_passed: bool = False
    mesh_validation_passed: bool = False
    numerics_can_proceed: bool = False
    physics_can_proceed: bool = False
    solver_success: bool = False
    success: bool = False
    warnings: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None


class SimpleGeometryRegressionReport(BaseModel):
    """Summary report for one cross-repo simple-geometry regression lane run."""

    report_type: str = "simple_geometry_regression_lane"
    started_at: datetime
    finished_at: datetime
    producer_repo_root: str
    consumer_repo_root: str
    output_root: str
    report_path: str
    fixtures_requested: List[str] = Field(default_factory=list)
    fixtures: List[SimpleGeometryRegressionFixtureResult] = Field(default_factory=list)
    total_fixtures: int = 0
    passed_fixtures: int = 0
    failed_fixtures: int = 0
    success: bool = False
    warnings: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
