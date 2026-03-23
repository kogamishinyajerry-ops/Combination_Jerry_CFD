"""
Mesh Builder Schemas

Defines all data structures for mesh building, quality evaluation, and patch mapping.
These schemas are designed to be consumed by Step 5 (foam_case_generator).
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator
from pathlib import Path


# =============================================================================
# Enums
# =============================================================================

class MeshBuildMode(str, Enum):
    """Mesh generation algorithm/mode"""
    GMSH = "gmsh"
    SNAPPY_FALLBACK = "snappy_fallback"


class MeshStatus(str, Enum):
    """Mesh building status"""
    SUCCESS = "success"
    PARTIAL = "partial"  # Mesh generated but with quality warnings
    FAILED = "failed"


class PatchType(str, Enum):
    """Patch boundary type classification"""
    INLET = "inlet"
    OUTLET = "outlet"
    WALL = "wall"
    SYMMETRY = "symmetry"
    EMPTY = "empty"
    UNKNOWN = "unknown"


class CandidateType(str, Enum):
    """Original boundary candidate type from Step 3"""
    PLANE = "plane"
    CYLINDER = "cylinder"
    BOX = "box"
    SPHERE = "sphere"
    COMPLEX = "complex"
    UNKNOWN = "unknown"


# =============================================================================
# Configuration Schemas
# =============================================================================

class MeshConfig(BaseModel):
    """
    Mesh generation configuration.

    v1 focuses on global sizing. Advanced local refinement will be added later.
    """
    build_mode: MeshBuildMode = Field(
        default=MeshBuildMode.GMSH,
        description="Mesh generation algorithm to use"
    )

    # Global sizing parameters
    characteristic_length_min: float = Field(
        default=1e-4,
        gt=0,
        description="Minimum mesh element size"
    )

    characteristic_length_max: float = Field(
        default=1e-2,
        gt=0,
        description="Maximum mesh element size"
    )

    global_size: float = Field(
        default=1e-3,
        gt=0,
        description="Target global mesh size (characteristic length)"
    )

    # Algorithm parameters
    algorithm: Optional[int] = Field(
        default=6,  # Delaunay 3D
        description="Gmsh mesh algorithm (1=Delaunay, 6=Frontal-Delaunay, etc.)"
    )

    optimize: bool = Field(
        default=True,
        description="Enable mesh optimization"
    )

    optimize_quality_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Target quality threshold for optimization"
    )

    # Geometry tolerance
    geometry_tolerance: float = Field(
        default=1e-6,
        gt=0,
        description="Tolerance for geometry healing/repair"
    )

    # OpenFOAM-specific (for future use)
    refinement_levels: Optional[int] = Field(
        default=None,
        description="Refinement levels for snappyHexMesh (future)"
    )

    # Metadata
    notes: Optional[str] = Field(
        default=None,
        description="User-provided notes or configuration rationale"
    )

    @validator('characteristic_length_max')
    def max_greater_than_min(cls, v, values):
        if 'characteristic_length_min' in values and v <= values['characteristic_length_min']:
            raise ValueError('characteristic_length_max must be greater than characteristic_length_min')
        return v


# =============================================================================
# Build Record Schemas
# =============================================================================

class MeshBuildRecord(BaseModel):
    """Single mesh building attempt record"""
    builder_name: str = Field(
        description="Name of the builder (e.g., 'gmsh', 'snappy_fallback')"
    )

    success: bool = Field(
        description="Whether the build completed successfully"
    )

    message: str = Field(
        description="Human-readable status message"
    )

    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Actual parameters used (snapshot of config)"
    )

    started_at: datetime = Field(
        description="Build start timestamp"
    )

    finished_at: Optional[datetime] = Field(
        default=None,
        description="Build completion timestamp (None if failed)"
    )

    duration_seconds: Optional[float] = Field(
        default=None,
        description="Build duration in seconds"
    )

    warnings: List[str] = Field(
        default_factory=list,
        description="Non-fatal warnings during build"
    )

    errors: List[str] = Field(
        default_factory=list,
        description="Fatal errors during build"
    )

    output_paths: Dict[str, str] = Field(
        default_factory=dict,
        description="Paths to generated files (raw_mesh, converted_mesh, etc.)"
    )


# =============================================================================
# Quality Metrics Schemas
# =============================================================================

class MeshQualityMetrics(BaseModel):
    """
    Mesh quality metrics.

    v1 provides basic metrics. Advanced metrics (non-orthogonality, skewness)
    will be added in v2 when OpenFOAM conversion is implemented.
    """
    # Basic counts
    node_count: int = Field(
        ge=0,
        description="Total number of nodes in the mesh"
    )

    element_count: int = Field(
        ge=0,
        description="Total number of elements (cells) in the mesh"
    )

    invalid_element_count: int = Field(
        ge=0,
        description="Number of elements failing quality checks"
    )

    # Quality measures (element quality 0-1, 1 is ideal)
    min_quality: float = Field(
        ge=0.0,
        le=1.0,
        description="Minimum element quality in the mesh"
    )

    max_quality: float = Field(
        ge=0.0,
        le=1.0,
        description="Maximum element quality in the mesh"
    )

    avg_quality: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Average element quality"
    )

    # Boundary/region info
    boundary_group_count: int = Field(
        ge=0,
        description="Number of boundary groups (patches)"
    )

    volume_region_count: int = Field(
        ge=0,
        description="Number of volume regions (usually 1 for single-domain flow)"
    )

    # Advanced metrics (optional, for future OpenFOAM conversion)
    non_orthogonality_max: Optional[float] = Field(
        default=None,
        description="Maximum non-orthogonality angle (degrees)"
    )

    skewness_max: Optional[float] = Field(
        default=None,
        description="Maximum skewness"
    )

    aspect_ratio_max: Optional[float] = Field(
        default=None,
        description="Maximum aspect ratio"
    )

    # Warnings and notes
    warnings: List[str] = Field(
        default_factory=list,
        description="Quality warnings (e.g., elements below threshold)"
    )

    notes: List[str] = Field(
        default_factory=list,
        description="Additional notes about quality assessment"
    )


# =============================================================================
# Patch Map Schemas
# =============================================================================

class PatchMapEntry(BaseModel):
    """
    Single patch mapping entry.

    Bridges Step 3 boundary_candidates to Step 5 OpenFOAM boundary conditions.
    """
    patch_name: str = Field(
        description="OpenFOAM patch name (will be used in boundary conditions)"
    )

    patch_type: PatchType = Field(
        default=PatchType.UNKNOWN,
        description="Classified boundary type"
    )

    candidate_type: CandidateType = Field(
        description="Original geometry type from Step 3"
    )

    source_refs: List[str] = Field(
        default_factory=list,
        description="References to Step 3 boundary_candidate IDs"
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score for type classification (0-1)"
    )

    element_count: Optional[int] = Field(
        default=None,
        description="Number of mesh elements on this patch"
    )

    surface_area: Optional[float] = Field(
        default=None,
        description="Surface area of this patch"
    )

    notes: Optional[str] = Field(
        default=None,
        description="Additional notes or user annotations"
    )

    # Step 3 linkage
    original_candidate_id: Optional[str] = Field(
        default=None,
        description="Original boundary candidate ID from Step 3"
    )


class PatchMap(BaseModel):
    """
    Complete patch mapping for a mesh.

    This is the primary artifact that Step 5 will consume to generate
    OpenFOAM boundary condition files.
    """
    case_id: int = Field(
        description="Case identifier"
    )

    patches: List[PatchMapEntry] = Field(
        default_factory=list,
        description="List of all patches in the mesh"
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (generation method, version, etc.)"
    )

    generated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Patch map generation timestamp"
    )

    # Derived statistics
    total_patches: int = Field(
        default=0,
        description="Total number of patches"
    )

    inlet_count: int = Field(
        default=0,
        description="Number of inlet patches"
    )

    outlet_count: int = Field(
        default=0,
        description="Number of outlet patches"
    )

    wall_count: int = Field(
        default=0,
        description="Number of wall patches"
    )

    @validator('total_patches', always=True)
    def calculate_total_patches(cls, v, values):
        return len(values.get('patches', []))

    @validator('inlet_count', 'outlet_count', 'wall_count', always=True)
    def calculate_patch_counts(cls, v, values):
        patches = values.get('patches', [])
        if cls.__name__ == 'inlet_count':
            return sum(1 for p in patches if p.patch_type == PatchType.INLET)
        elif cls.__name__ == 'outlet_count':
            return sum(1 for p in patches if p.patch_type == PatchType.OUTLET)
        elif cls.__name__ == 'wall_count':
            return sum(1 for p in patches if p.patch_type == PatchType.WALL)
        return v


# =============================================================================
# Readiness Schemas
# =============================================================================

class MeshReadiness(BaseModel):
    """
    Mesh readiness assessment for Step 5.

    Provides a go/no-go decision for proceeding to OpenFOAM case generation.
    """
    mesh_ready: bool = Field(
        description="Whether the mesh is ready for Step 5 (foam_case_generator)"
    )

    blocking_reasons: List[str] = Field(
        default_factory=list,
        description="Reasons why the mesh is not ready (empty if ready)"
    )

    warnings: List[str] = Field(
        default_factory=list,
        description="Non-blocking warnings (mesh is usable but with caveats)"
    )

    recommended_next_step: str = Field(
        description="Recommended action (e.g., 'proceed_to_step5', 'refine_mesh', 'review_quality')"
    )

    quality_gate_passed: bool = Field(
        description="Whether quality thresholds were met"
    )

    patch_map_complete: bool = Field(
        description="Whether patch map generation was successful"
    )


# =============================================================================
# Summary and Report Schemas
# =============================================================================

class MeshSummary(BaseModel):
    """High-level summary of mesh building result"""
    build_mode: MeshBuildMode = Field(
        description="Mesh generation mode used"
    )

    success: bool = Field(
        description="Whether mesh building completed successfully"
    )

    status: MeshStatus = Field(
        description="Detailed status (success/partial/failed)"
    )

    blocking_reason: Optional[str] = Field(
        default=None,
        description="Primary reason for failure (if failed)"
    )

    patch_count: int = Field(
        ge=0,
        description="Number of patches identified"
    )

    element_count: int = Field(
        ge=0,
        description="Total number of elements"
    )

    quality_gate_result: bool = Field(
        description="Whether mesh passed quality gate"
    )

    readiness: MeshReadiness = Field(
        description="Detailed readiness assessment"
    )


class MeshReport(BaseModel):
    """
    Complete mesh building report.

    This is the primary artifact that will be saved and consumed by Step 5.
    """
    # Identification
    case_id: int = Field(
        description="Case identifier"
    )

    # Build info
    build_mode: MeshBuildMode = Field(
        description="Mesh generation mode used"
    )

    started_at: datetime = Field(
        description="Mesh building start timestamp"
    )

    finished_at: datetime = Field(
        description="Mesh building completion timestamp"
    )

    duration_seconds: float = Field(
        ge=0,
        description="Total mesh building duration"
    )

    # Configuration snapshot
    config: MeshConfig = Field(
        description="Configuration used for this build (snapshot)"
    )

    # Build record
    build_record: MeshBuildRecord = Field(
        description="Detailed build record"
    )

    # Summary
    summary: MeshSummary = Field(
        description="High-level summary"
    )

    # Quality assessment
    quality_metrics: MeshQualityMetrics = Field(
        description="Mesh quality metrics"
    )

    # Patch mapping
    patch_map_path: str = Field(
        description="Path to patch_map.json artifact"
    )

    # Output paths
    raw_mesh_path: str = Field(
        description="Path to raw mesh file (e.g., .msh)"
    )

    converted_mesh_path: Optional[str] = Field(
        default=None,
        description="Path to OpenFOAM mesh (if converted)"
    )

    # Additional artifacts
    build_log_path: Optional[str] = Field(
        default=None,
        description="Path to detailed build log"
    )

    # Metadata
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (version, git commit, etc.)"
    )

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
