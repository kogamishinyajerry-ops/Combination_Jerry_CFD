"""
Configuration for Geometry Healing module.

This module defines default thresholds and options for healing actions.
"""

from pydantic import BaseModel, Field


class ToleranceRepairConfig(BaseModel):
    """Configuration for tolerance-based repair."""

    enabled: bool = True
    tolerance: float = Field(
        1e-6,
        description="Tolerance value for geometric fixes",
    )
    max_iterations: int = Field(
        3,
        description="Maximum number of repair iterations",
    )


class SmallFeatureCleanupConfig(BaseModel):
    """Configuration for small feature cleanup."""

    enabled: bool = True
    min_face_area: float = Field(
        1e-9,
        description="Faces below this area will be removed",
    )
    min_edge_length: float = Field(
        1e-9,
        description="Edges below this length will be collapsed",
    )
    volume_threshold: float = Field(
        1e-12,
        description="Solids below this volume are candidates for removal",
    )


class SewFacesConfig(BaseModel):
    """Configuration for face sewing."""

    enabled: bool = True
    tolerance: float = Field(
        1e-6,
        description="Tolerance for sewing operations",
    )


class RemoveDuplicatesConfig(BaseModel):
    """Configuration for duplicate removal."""

    enabled: bool = True
    volume_tolerance: float = Field(
        0.01,
        description="Relative volume difference to consider duplicate",
    )
    position_tolerance: float = Field(
        1e-6,
        description="Position difference to consider duplicate",
    )


class HealShapesConfig(BaseModel):
    """Configuration for shape healing."""

    enabled: bool = True
    fix_orientation: bool = True
    fix_non_manifold: bool = True
    sewing: bool = True


class GeometryHealerConfig(BaseModel):
    """Complete configuration for geometry healing."""

    tolerance_repair: ToleranceRepairConfig = Field(
        default_factory=ToleranceRepairConfig
    )
    small_feature_cleanup: SmallFeatureCleanupConfig = Field(
        default_factory=SmallFeatureCleanupConfig
    )
    sew_faces: SewFacesConfig = Field(
        default_factory=SewFacesConfig
    )
    remove_duplicates: RemoveDuplicatesConfig = Field(
        default_factory=RemoveDuplicatesConfig
    )
    heal_shapes: HealShapesConfig = Field(
        default_factory=HealShapesConfig
    )

    # Global settings
    run_residual_recheck: bool = True
    max_healing_actions: int = Field(
        100,
        description="Maximum number of healing actions to run",
    )
    preserve_original: bool = Field(
        True,
        description="Always keep original geometry safe",
    )
