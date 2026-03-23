"""
Mesh Builder Configuration

Configuration classes for mesh building service.
"""

from typing import Optional, List, Dict, Any
from pathlib import Path
from pydantic import BaseModel, Field, validator

from .schemas import MeshBuildMode, MeshConfig


class MeshBuilderServiceConfig(BaseModel):
    """
    Main configuration for MeshBuilderService.

    Controls service-level behavior like output paths, timeouts, and
    integration with the rest of the system.
    """
    # Base output directory
    output_base_dir: Path = Field(
        default=Path("output/mesh"),
        description="Base directory for mesh output files"
    )

    # Timeout settings
    meshing_timeout_seconds: int = Field(
        default=300,  # 5 minutes
        gt=0,
        description="Maximum time to wait for meshing to complete"
    )

    quality_evaluation_timeout_seconds: int = Field(
        default=60,
        gt=0,
        description="Maximum time for quality evaluation"
    )

    # Gmsh-specific settings
    gmsh_executable: Optional[str] = Field(
        default=None,
        description="Path to Gmsh executable (if not in PATH)"
    )

    gmsh_verbose: int = Field(
        default=0,
        ge=0,
        le=5,
        description="Gmsh verbosity level (0=silent, 5=very verbose)"
    )

    gmsh_num_threads: Optional[int] = Field(
        default=None,
        ge=1,
        description="Number of threads for Gmsh (None=auto)"
    )

    # OpenFOAM settings (for future conversion)
    openfoam_convert_enabled: bool = Field(
        default=False,
        description="Enable OpenFOAM mesh conversion (v2 feature)"
    )

    openfoam_executable: Optional[str] = Field(
        default=None,
        description="Path to OpenFOAM installation (for conversion)"
    )

    # Quality evaluation settings
    enable_quality_evaluation: bool = Field(
        default=True,
        description="Enable automatic quality evaluation"
    )

    quality_thresholds: Dict[str, Any] = Field(
        default_factory=dict,
        description="Custom quality thresholds (overrides defaults)"
    )

    # Patch mapping settings
    enable_auto_patch_classification: bool = Field(
        default=True,
        description="Enable automatic patch type classification"
    )

    patch_confidence_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum confidence for automatic patch classification"
    )

    # Retry settings
    max_retry_attempts: int = Field(
        default=1,
        ge=0,
        description="Maximum number of retry attempts for failed builds"
    )

    retry_on_partial_success: bool = Field(
        default=False,
        description="Whether to retry on partial success (quality warnings)"
    )

    # Logging
    enable_detailed_logging: bool = Field(
        default=True,
        description="Enable detailed build logs"
    )

    log_format: str = Field(
        default="json",
        description="Log format (json or text)"
    )

    # Integration
    validate_step3_artifacts: bool = Field(
        default=True,
        description="Validate Step 3 artifacts before meshing"
    )

    preserve_step3_artifacts: bool = Field(
        default=True,
        description="Preserve Step 3 artifacts (don't modify or delete)"
    )


class GmshBuilderConfig(BaseModel):
    """
    Configuration specific to GmshBuilder.

    Extends MeshConfig with Gmsh-specific settings.
    """
    # Inherits from MeshConfig
    base_config: MeshConfig = Field(
        default_factory=MeshConfig,
        description="Base mesh configuration"
    )

    # Gmsh algorithm
    algorithm: int = Field(
        default=6,  # Frontal-Delaunay
        ge=1,
        le=9,
        description="Gmsh mesh algorithm"
    )

    # Optimization
    optimize: bool = Field(
        default=True,
        description="Enable mesh optimization"
    )

    optimize_algorithm: int = Field(
        default=3,  # Full NetGen optimization
        ge=0,
        le=3,
        description="Optimization algorithm (0=none, 1=no swap, 2=mesh, 3=full)"
    )

    optimize_quality_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Target quality for optimization"
    )

    optimize_max_iterations: int = Field(
        default=100,
        ge=1,
        description="Maximum optimization iterations"
    )

    # Mesh size fields
    use_size_field: bool = Field(
        default=False,
        description="Use custom size field (v2 feature)"
    )

    # Geometry repair
    auto_heal_geometry: bool = Field(
        default=True,
        description="Enable automatic geometry healing before meshing"
    )

    geometry_tolerance: float = Field(
        default=1e-6,
        gt=0,
        description="Tolerance for geometry healing"
    )

    # Mesh recombination
    recombine: bool = Field(
        default=False,
        description="Recombine triangles to quads (2D) or tets to hexes (3D, v2)"
    )

    # Advanced options
    mesh_size_from_curvature: bool = Field(
        default=False,
        description="Adapt mesh size based on curvature (v2)"
    )

    min_elements_per_curve: int = Field(
        default=2,
        ge=1,
        description="Minimum elements per curve"
    )

    min_elements_per_surface: int = Field(
        default=2,
        ge=1,
        description="Minimum elements per surface"
    )


class SnappyBuilderConfig(BaseModel):
    """
    Configuration for snappyHexMesh builder (v1 placeholder).

    This is a placeholder for future snappyHexMesh integration.
    """
    # Base config
    base_config: MeshConfig = Field(
        default_factory=MeshConfig,
        description="Base mesh configuration"
    )

    # snappyHexMesh-specific (placeholder)
    castellated_mesh: bool = Field(
        default=True,
        description="Enable castellated mesh stage"
    )

    snap: bool = Field(
        default=True,
        description="Enable snap stage"
    )

    add_layers: bool = Field(
        default=False,
        description="Enable boundary layer addition"
    )

    # Refinement levels (placeholder)
    global_refinement_level: int = Field(
        default=0,
        ge=0,
        description="Global refinement level"
    )

    refinement_regions: Dict[str, int] = Field(
        default_factory=dict,
        description="Regional refinement levels (v2)"
    )

    # Feature edge refinement
    feature_edge_refinement: int = Field(
        default=0,
        ge=0,
        description="Feature edge refinement level"
    )

    # Boundary layers
    n_layers: int = Field(
        default=0,
        ge=0,
        description="Number of boundary layers (v2)"
    )

    layer_expansion_ratio: float = Field(
        default=1.0,
        gt=1.0,
        description="Boundary layer expansion ratio (v2)"
    )

    # Note: v1 does not implement snappyHexMesh
    is_v1_placeholder: bool = Field(
        default=True,
        description="Flag indicating this is a v1 placeholder configuration"
    )


# =============================================================================
# Configuration Factory
# =============================================================================

def create_mesh_config(
    build_mode: MeshBuildMode = MeshBuildMode.GMSH,
    **kwargs
) -> MeshConfig:
    """
    Create a MeshConfig with sensible defaults for the given build mode.

    Args:
        build_mode: Mesh building mode
        **kwargs: Additional configuration overrides

    Returns:
        MeshConfig instance
    """
    # Mode-specific defaults
    if build_mode == MeshBuildMode.GMSH:
        defaults = {
            "characteristic_length_min": 1e-4,
            "characteristic_length_max": 1e-2,
            "global_size": 1e-3,
            "algorithm": 6,  # Frontal-Delaunay
            "optimize": True,
            "optimize_quality_threshold": 0.7,
            "geometry_tolerance": 1e-6,
        }
    elif build_mode == MeshBuildMode.SNAPPY_FALLBACK:
        defaults = {
            "characteristic_length_min": 1e-4,
            "characteristic_length_max": 1e-1,
            "global_size": 5e-3,
            "optimize": False,  # snappy handles optimization differently
            "geometry_tolerance": 1e-5,
        }
    else:
        defaults = {}

    # Merge with user overrides
    defaults.update(kwargs)
    return MeshConfig(build_mode=build_mode, **defaults)


def create_builder_config(
    build_mode: MeshBuildMode,
    **kwargs
) -> GmshBuilderConfig | SnappyBuilderConfig:
    """
    Create a builder-specific configuration.

    Args:
        build_mode: Mesh building mode
        **kwargs: Additional configuration overrides

    Returns:
        GmshBuilderConfig or SnappyBuilderConfig
    """
    base_config = create_mesh_config(build_mode, **kwargs)

    if build_mode == MeshBuildMode.GMSH:
        return GmshBuilderConfig(
            base_config=base_config,
            **{k: v for k, v in kwargs.items() if k in GmshBuilderConfig.__fields__}
        )
    elif build_mode == MeshBuildMode.SNAPPY_FALLBACK:
        return SnappyBuilderConfig(
            base_config=base_config,
            **{k: v for k, v in kwargs.items() if k in SnappyBuilderConfig.__fields__}
        )
    else:
        raise ValueError(f"Unsupported build mode: {build_mode}")
