"""Configuration for geometry intelligence intake."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .schemas import GEOMETRY_INTAKE_SCHEMA_VERSION


class GeometryIntakeConfig(BaseModel):
    """Tunable policy knobs for geometry intake validation."""

    model_config = ConfigDict(extra="forbid")

    supported_schema_versions: tuple[str, ...] = (GEOMETRY_INTAKE_SCHEMA_VERSION,)
    allowed_case_statuses: tuple[str, ...] = (
        "healed",
        "healed_with_issues",
        "domain_ready",
        "meshed",
        "mesh_verified",
        "planned",
        "case_generated",
        "generated_with_warnings",
    )
    required_artifacts: dict[str, str] = Field(
        default_factory=lambda: {
            "geometry_semantics": "geometry_semantics.json",
            "repair_plan": "repair_plan.json",
            "mesh_strategy": "mesh_strategy.json",
            "bc_strategy": "bc_strategy.json",
            "initial_field_priors": "initial_field_priors.json",
        }
    )
    success_next_stage: str = "physics_planning"
    failure_next_stage: str = "needs_review"
    require_wall_bc_for_relevant_geometry: bool = True
    require_rotating_mesh_targets: bool = True
