"""
Mesh Builder Configuration
"""

from typing import Optional, List, Dict, Any
from pathlib import Path
from pydantic import BaseModel, Field

from .schemas import MeshBuildMode, MeshConfig


class MeshBuilderServiceConfig(BaseModel):
    """Main configuration for MeshBuilderService"""
    output_base_dir: Path = Field(default=Path("artifacts/mesh"))
    meshing_timeout_seconds: int = Field(default=300, gt=0)
    quality_evaluation_timeout_seconds: int = Field(default=60, gt=0)
    gmsh_executable: Optional[str] = Field(default=None)
    gmsh_verbose: int = Field(default=0, ge=0, le=5)
    gmsh_num_threads: Optional[int] = Field(default=None, ge=1)
    openfoam_convert_enabled: bool = Field(default=False)
    openfoam_executable: Optional[str] = Field(default=None)
    enable_quality_evaluation: bool = Field(default=True)
    quality_thresholds: Dict[str, Any] = Field(default_factory=dict)
    enable_auto_patch_classification: bool = Field(default=True)
    patch_confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    max_retry_attempts: int = Field(default=1, ge=0)
    retry_on_partial_success: bool = Field(default=False)
    enable_detailed_logging: bool = Field(default=True)
    log_format: str = Field(default="json")
    validate_step3_artifacts: bool = Field(default=True)
    preserve_step3_artifacts: bool = Field(default=True)


class GmshBuilderConfig(BaseModel):
    """Configuration specific to GmshBuilder"""
    base_config: MeshConfig = Field(default_factory=MeshConfig)
    algorithm: int = Field(default=6, ge=1, le=9)
    optimize: bool = Field(default=True)
    optimize_algorithm: int = Field(default=3, ge=0, le=3)
    optimize_quality_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    optimize_max_iterations: int = Field(default=100, ge=1)
    use_size_field: bool = Field(default=False)
    auto_heal_geometry: bool = Field(default=True)
    geometry_tolerance: float = Field(default=1e-6, gt=0)
    recombine: bool = Field(default=False)
    mesh_size_from_curvature: bool = Field(default=False)
    min_elements_per_curve: int = Field(default=2, ge=1)
    min_elements_per_surface: int = Field(default=2, ge=1)


class SnappyBuilderConfig(BaseModel):
    """Configuration for snappyHexMesh builder (v1 placeholder)"""
    base_config: MeshConfig = Field(default_factory=MeshConfig)
    castellated_mesh: bool = Field(default=True)
    snap: bool = Field(default=True)
    add_layers: bool = Field(default=False)
    global_refinement_level: int = Field(default=0, ge=0)
    refinement_regions: Dict[str, int] = Field(default_factory=dict)
    feature_edge_refinement: int = Field(default=0, ge=0)
    n_layers: int = Field(default=0, ge=0)
    layer_expansion_ratio: float = Field(default=1.0, gt=1.0)
    is_v1_placeholder: bool = Field(default=True)


def create_mesh_config(build_mode: MeshBuildMode = MeshBuildMode.GMSH, **kwargs) -> MeshConfig:
    """Create a MeshConfig with sensible defaults"""
    if build_mode == MeshBuildMode.GMSH:
        defaults = {
            "characteristic_length_min": 1e-4,
            "characteristic_length_max": 1e-2,
            "global_size": 1e-3,
            "algorithm": 6,
            "optimize": True,
            "optimize_quality_threshold": 0.7,
            "geometry_tolerance": 1e-6,
        }
    elif build_mode == MeshBuildMode.SNAPPY_FALLBACK:
        defaults = {
            "characteristic_length_min": 1e-4,
            "characteristic_length_max": 1e-1,
            "global_size": 5e-3,
            "optimize": False,
            "geometry_tolerance": 1e-5,
        }
    else:
        defaults = {}

    defaults.update(kwargs)
    return MeshConfig(build_mode=build_mode, **defaults)


def create_builder_config(build_mode: MeshBuildMode, **kwargs):
    """Create a builder-specific configuration"""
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
