"""
Domain builder service configuration.
"""

from pydantic import BaseModel, Field


class ExternalFlowConfig(BaseModel):
    """Configuration for external flow domain building."""

    enabled: bool = True
    expansion_ratios: tuple = Field(
        (2.0, 1.5, 1.5, 2.0),
        description="Expansion ratios (x+, y-, z-, z+)",
    )
    min_padding: float = Field(
        0.1,
        description="Minimum padding as ratio of bounding box",
    )
    obstacle_inflation: float = Field(
        0.001,
        description="Slight inflation to prevent exact touching",
    )


class InternalFlowConfig(BaseModel):
    """Configuration for internal flow domain building."""

    enabled: bool = True
    max_cavity_volume: float = Field(
        1.0,
        description="Maximum cavity volume to process (m^3)",
    )
    min_cavity_volume: float = Field(
        1e-6,
        description="Minimum cavity volume to consider",
    )
    max_openings: int = Field(
        5,
        description="Maximum number of openings to allow",
    )


class DomainBuilderConfig(BaseModel):
    """Complete configuration for domain building."""

    external_flow: ExternalFlowConfig = Field(
        default_factory=ExternalFlowConfig
    )
    internal_flow: InternalFlowConfig = Field(
        default_factory=InternalFlowConfig
    )

    # Boundary detection
    face_area_threshold: float = Field(
        1e-6,
        description="Minimum face area to be considered a boundary",
    )
    planar_face_preference: float = Field(
        0.95,
        description="Preference for planar faces as boundaries",
    )
    normal_variance_threshold: float = Field(
        0.1,
        description="Maximum variance in normal vectors for grouping",
    )

    # Region detection
    min_region_volume: float = Field(
        1e-6,
        description="Minimum volume to consider as a region",
    )
