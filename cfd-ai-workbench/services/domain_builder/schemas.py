"""
Core schemas for Domain Building.

This module defines Pydantic models for domain reports,
boundary candidates, and region maps.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class DomainBuildMode(str, Enum):
    """Domain build modes."""

    EXTERNAL_FLOW = "external_flow"
    INTERNAL_FLOW = "internal_flow"


class BoundaryCandidateType(str, Enum):
    """Types of boundary candidates."""

    EXTERNAL_FARFIELD = "external_farfield"
    OBSTACLE_SURFACE = "obstacle_surface"
    INLET_CANDIDATE = "inlet_candidate"
    OUTLET_CANDIDATE = "outlet_candidate"
    WALL = "wall"
    SYMMETRY_CANDIDATE = "symmetry_candidate"


class RegionType(str, Enum):
    """Types of regions."""

    FLUID_REGION = "fluid_region"
    OBSTACLE_REGION = "obstacle_region"
    FARFIELD_REGION = "farfield_region"


class BoundaryCandidate(BaseModel):
    """A candidate boundary for CFD boundary conditions."""

    candidate_id: str = Field(..., description="Unique identifier")
    candidate_type: BoundaryCandidateType = Field(..., description="Type of boundary")
    source_entity_refs: list[str] = Field(..., description="Source geometry entity refs")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    description: str = Field(..., description="Human-readable description")
    metrics: Optional[dict[str, Any]] = Field(None, description="Additional metrics")
    location: Optional[tuple[float, float, float]] = Field(None, description="Centroid location")


class RegionInfo(BaseModel):
    """Information about a region in the domain."""

    region_id: str = Field(..., description="Unique identifier")
    region_type: RegionType = Field(..., description="Type of region")
    solid_id: Optional[int] = Field(None, description="Source solid ID")
    volume: Optional[float] = Field(None, ge=0.0, description="Region volume")
    surface_area: Optional[float] = Field(None, ge=0.0, description="Surface area")
    bounding_box: Optional[dict[str, tuple[float, float, float]]] = Field(None, description="Bounding box")


class RegionMap(BaseModel):
    """Map of regions and their relationships."""

    fluid_regions: list[RegionInfo] = Field(default_factory=list)
    obstacle_regions: list[RegionInfo] = Field(default_factory=list)
    boundary_groups: dict[str, list[str]] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class DomainSummary(BaseModel):
    """Summary statistics for domain building."""

    build_mode: DomainBuildMode = Field(...)
    success: bool = Field(...)
    blocking_reason: Optional[str] = Field(None)
    boundary_candidate_count: int = Field(..., ge=0)
    region_count: int = Field(..., ge=0)
    volume: Optional[float] = Field(None, ge=0.0)
    bounding_box: Optional[dict[str, tuple[float, float, float]]] = Field(None)


class DomainReport(BaseModel):
    """Complete report of domain building."""

    case_id: int = Field(...)
    build_mode: DomainBuildMode = Field(...)
    started_at: datetime = Field(...)
    finished_at: datetime = Field(...)
    summary: DomainSummary = Field(...)
    boundary_candidates: list[BoundaryCandidate] = Field(...)
    region_map: RegionMap = Field(...)
    output_domain_geometry_path: str = Field(...)
    output_geometry_format: str = Field(default="STEP")
    domain_builder_version: str = Field(default="1.0.0")
