"""
Core data schemas for Geometry Healing and Domain Building.

This module defines Pydantic models for:
- Healing reports and action records
- Domain reports and boundary candidates
- Region maps and build summaries
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, Any

from pydantic import BaseModel, Field, field_validator


class HealingActionType(str, Enum):
    """Types of healing actions."""

    # Primary healing actions
    HEAL_SHAPES = "heal_shapes"
    SEW_FACES = "sew_faces"
    REMOVE_DUPLICATES = "remove_duplicates"
    TOLERANCE_REPAIR = "tolerance_repair"
    SMALL_FEATURE_CLEANUP = "small_feature_cleanup"

    # Meta actions
    RESIDUAL_RECHECK = "residual_recheck"


class HealingActionRecord(BaseModel):
    """
    Record of a single healing action execution.

    Captures what was done, result, and metrics.
    """

    action_type: HealingActionType = Field(
        ...,
        description="Type of healing action performed",
    )
    success: bool = Field(
        ...,
        description="Whether the action completed successfully",
    )
    message: str = Field(
        ...,
        description="Human-readable description of the result",
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Parameters used for this action",
    )
    affected_entities_count: int = Field(
        0,
        ge=0,
        description="Number of geometry entities affected",
    )
    before_metrics: Optional[dict[str, Any]] = Field(
        None,
        description="Geometry metrics before healing",
    )
    after_metrics: Optional[dict[str, Any]] = Field(
        None,
        description="Geometry metrics after healing",
    )
    error_details: Optional[str] = Field(
        None,
        description="Error details if action failed",
    )
    duration_ms: Optional[float] = Field(
        None,
        description="Action duration in milliseconds",
    )


class GeometryStability(str, Enum):
    """Stability level of geometry after healing."""

    STABLE = "stable"                  # All critical issues resolved
    IMPROVED = "improved"              # Some issues fixed, others remain
    UNCHANGED = "unchanged"            # Healing had no effect
    DEGRADED = "degraded"              # Geometry got worse (should be rare)


class HealingSummary(BaseModel):
    """
    Summary statistics for the healing process.
    """

    actions_run: int = Field(
        ...,
        ge=0,
        description="Total number of healing actions attempted",
    )
    success_count: int = Field(
        ...,
        ge=0,
        description="Number of successful actions",
    )
    failed_count: int = Field(
        ...,
        ge=0,
        description="Number of failed actions",
    )
    geometry_stability: GeometryStability = Field(
        ...,
        description="Overall geometry stability after healing",
    )
    residual_readiness: bool = Field(
        ...,
        description="Whether geometry is ready for domain building",
    )
    blocking_failures: list[str] = Field(
        default_factory=list,
        description="Reasons why geometry is not ready for domain building",
    )
    issues_resolved: int = Field(
        0,
        ge=0,
        description="Number of quality issues resolved",
    )
    issues_remaining: int = Field(
        0,
        ge=0,
        description="Number of quality issues remaining",
    )


class HealingReport(BaseModel):
    """
    Complete report of the geometry healing process.

    Generated after healing actions are executed.
    """

    case_id: int = Field(
        ...,
        description="ID of the case being healed",
    )
    source_geometry: str = Field(
        ...,
        description="Path to the original CAD file",
    )
    started_at: datetime = Field(
        ...,
        description="When healing started",
    )
    finished_at: datetime = Field(
        ...,
        description="When healing finished",
    )

    # Action records
    actions: list[HealingActionRecord] = Field(
        ...,
        description="All healing actions performed",
    )

    # Summary
    summary: HealingSummary = Field(
        ...,
        description="Summary statistics",
    )

    # Output
    output_geometry_path: str = Field(
        ...,
        description="Path to the healed geometry file",
    )
    output_geometry_format: str = Field(
        default="STEP",
        description="Format of the healed geometry",
    )

    # Optional residual report
    residual_quality_report_path: Optional[str] = Field(
        None,
        description="Path to residual quality report if recheck was run",
    )

    # Metadata
    healing_version: str = Field(
        "1.0.0",
        description="Version of the healing pipeline",
    )


class DomainBuildMode(str, Enum):
    """Domain build modes."""

    EXTERNAL_FLOW = "external_flow"
    INTERNAL_FLOW = "internal_flow"


class BoundaryCandidateType(str, Enum):
    """Types of boundary candidates."""

    # External flow boundaries
    EXTERNAL_FARFIELD = "external_farfield"
    OBSTACLE_SURFACE = "obstacle_surface"
    INLET_CANDIDATE = "inlet_candidate"
    OUTLET_CANDIDATE = "outlet_candidate"
    SYMMETRY_CANDIDATE = "symmetry_candidate"

    # Internal flow boundaries
    WALL = "wall"
    INLET = "inlet"
    OUTLET = "outlet"


class BoundaryCandidate(BaseModel):
    """
    A candidate boundary for CFD boundary conditions.

    Generated from geometry analysis, these are candidates
    that will be converted to actual patches in Step 5.
    """

    candidate_id: str = Field(
        ...,
        description="Unique identifier for this candidate",
    )
    candidate_type: BoundaryCandidateType = Field(
        ...,
        description="Type of boundary candidate",
    )
    source_entity_refs: list[str] = Field(
        ...,
        description="References to source geometry entities",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for this classification",
    )
    description: str = Field(
        ...,
        description="Human-readable description",
    )
    metrics: Optional[dict[str, Any]] = Field(
        None,
        description="Additional metrics (area, centroid, normal, etc.)",
    )


class RegionType(str, Enum):
    """Types of regions in the domain."""

    FLUID_REGION = "fluid_region"
    OBSTACLE_REGION = "obstacle_region"
    FARFIELD_REGION = "farfield_region"


class RegionInfo(BaseModel):
    """Information about a region in the domain."""

    region_id: str = Field(
        ...,
        description="Unique identifier",
    )
    region_type: RegionType = Field(
        ...,
        description="Type of region",
    )
    solid_id: Optional[int] = Field(
        None,
        description="Source solid ID (if applicable)",
    )
    volume: Optional[float] = Field(
        None,
        ge=0.0,
        description="Region volume (if computed)",
    )
    surface_area: Optional[float] = Field(
        None,
        ge=0.0,
        description="Surface area (if computed)",
    )
    bounding_box: Optional[dict[str, tuple[float, float, float]]] = Field(
        None,
        description="Bounding box (min, max)",
    )


class RegionMap(BaseModel):
    """
    Map of regions and their relationships.

    Provides the structure that mesh_builder and
    foam_case_generator will use to assign patches.
    """

    fluid_regions: list[RegionInfo] = Field(
        default_factory=list,
        description="Regions that contain fluid",
    )
    obstacle_regions: list[RegionInfo] = Field(
        default_factory=list,
        description="Regions that are obstacles",
    )
    boundary_groups: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Maps boundary type to list of candidate IDs",
    )
    notes: list[str] = Field(
        default_factory=list,
        description="Additional notes for the next steps",
    )


class DomainSummary(BaseModel):
    """
    Summary statistics for domain building.
    """

    build_mode: DomainBuildMode = Field(
        ...,
        description="Domain build mode used",
    )
    success: bool = Field(
        ...,
        description="Whether domain building succeeded",
    )
    blocking_reason: Optional[str] = Field(
        None,
        description="Reason for blocking if not success",
    )
    boundary_candidate_count: int = Field(
        ...,
        ge=0,
        description="Total number of boundary candidates found",
    )
    region_count: int = Field(
        ...,
        ge=0,
        description="Number of regions identified",
    )
    volume: Optional[float] = Field(
        None,
        ge=0.0,
        description="Total fluid volume (if computed)",
    )
    bounding_box: Optional[dict[str, tuple[float, float, float]]] = Field(
        None,
        description="Bounding box of the fluid domain",
    )


class DomainReport(BaseModel):
    """
    Complete report of the domain building process.

    Generated after the fluid domain is constructed.
    """

    case_id: int = Field(
        ...,
        description="ID of the case",
    )
    build_mode: DomainBuildMode = Field(
        ...,
        description="Build mode used",
    )
    started_at: datetime = Field(
        ...,
        description="When domain building started",
    )
    finished_at: datetime = Field(
        ...,
        description="When domain building finished",
    )

    # Summary
    summary: DomainSummary = Field(
        ...,
        description="Summary statistics",
    )

    # Outputs
    boundary_candidates: list[BoundaryCandidate] = Field(
        ...,
        description="All boundary candidates found",
    )
    region_map: RegionMap = Field(
        ...,
        description="Region map for mesh_builder",
    )

    # Output geometry
    output_domain_geometry_path: str = Field(
        ...,
        description="Path to the fluid domain geometry file",
    )
    output_geometry_format: str = Field(
        default="STEP",
        description="Format of the output geometry",
    )

    # Metadata
    domain_builder_version: str = Field(
        "1.0.0",
        description="Version of the domain builder",
    )


# Update enums to include new artifact types
class ExtendedArtifactType(str, Enum):
    """Extended artifact types for Step 3."""

    # Healing artifacts
    HEALING_REPORT = "healing_report"
    GEOMETRY_HEALED = "geometry_healed"
    HEAL_LOG = "heal_log"

    # Domain artifacts
    FLUID_DOMAIN = "fluid_domain"
    BOUNDARY_CANDIDATES = "boundary_candidates"
    REGION_MAP = "region_map"
    DOMAIN_REPORT = "domain_report"
