"""
Mesh Builder Schemas

Defines all data structures for mesh building, quality evaluation, and patch mapping.
These schemas are designed to be consumed by Step 5 (foam_case_generator).
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator


class MeshBuildMode(str, Enum):
    """Mesh generation algorithm/mode"""
    GMSH = "gmsh"
    SNAPPY_FALLBACK = "snappy_fallback"


class MeshStatus(str, Enum):
    """Mesh building status"""
    SUCCESS = "success"
    PARTIAL = "partial"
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


class MeshConfig(BaseModel):
    """Mesh generation configuration"""
    build_mode: MeshBuildMode = Field(default=MeshBuildMode.GMSH)
    characteristic_length_min: float = Field(default=1e-4, gt=0)
    characteristic_length_max: float = Field(default=1e-2, gt=0)
    global_size: float = Field(default=1e-3, gt=0)
    algorithm: Optional[int] = Field(default=6)
    optimize: bool = Field(default=True)
    optimize_quality_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    geometry_tolerance: float = Field(default=1e-6, gt=0)
    refinement_levels: Optional[int] = Field(default=None)
    notes: Optional[str] = Field(default=None)

    @validator('characteristic_length_max')
    def max_greater_than_min(cls, v, values):
        if 'characteristic_length_min' in values and v <= values['characteristic_length_min']:
            raise ValueError('characteristic_length_max must be greater than characteristic_length_min')
        return v


class MeshBuildRecord(BaseModel):
    """Single mesh building attempt record"""
    builder_name: str
    success: bool
    message: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    output_paths: Dict[str, str] = Field(default_factory=dict)


class MeshQualityMetrics(BaseModel):
    """Mesh quality metrics"""
    node_count: int = Field(ge=0)
    element_count: int = Field(ge=0)
    invalid_element_count: int = Field(ge=0)
    min_quality: float = Field(ge=0.0, le=1.0)
    max_quality: float = Field(ge=0.0, le=1.0)
    avg_quality: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    boundary_group_count: int = Field(ge=0)
    volume_region_count: int = Field(ge=0)
    non_orthogonality_max: Optional[float] = Field(default=None)
    skewness_max: Optional[float] = Field(default=None)
    aspect_ratio_max: Optional[float] = Field(default=None)
    warnings: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class PatchMapEntry(BaseModel):
    """Single patch mapping entry"""
    patch_name: str
    patch_type: PatchType = Field(default=PatchType.UNKNOWN)
    candidate_type: CandidateType
    source_refs: List[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    element_count: Optional[int] = Field(default=None)
    surface_area: Optional[float] = Field(default=None)
    notes: Optional[str] = Field(default=None)
    original_candidate_id: Optional[str] = Field(default=None)


class PatchMap(BaseModel):
    """Complete patch mapping for a mesh"""
    case_id: int
    patches: List[PatchMapEntry] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    total_patches: int = Field(default=0)
    inlet_count: int = Field(default=0)
    outlet_count: int = Field(default=0)
    wall_count: int = Field(default=0)

    @validator('total_patches', always=True)
    def calculate_total_patches(cls, v, values):
        return len(values.get('patches', []))

    @validator('inlet_count', always=True)
    def calculate_inlet_count(cls, v, values):
        return sum(1 for p in values.get('patches', []) if p.patch_type == PatchType.INLET)

    @validator('outlet_count', always=True)
    def calculate_outlet_count(cls, v, values):
        return sum(1 for p in values.get('patches', []) if p.patch_type == PatchType.OUTLET)

    @validator('wall_count', always=True)
    def calculate_wall_count(cls, v, values):
        return sum(1 for p in values.get('patches', []) if p.patch_type == PatchType.WALL)


class MeshReadiness(BaseModel):
    """Mesh readiness assessment for Step 5"""
    mesh_ready: bool
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    recommended_next_step: str
    quality_gate_passed: bool
    patch_map_complete: bool


class MeshSummary(BaseModel):
    """High-level summary of mesh building result"""
    build_mode: MeshBuildMode
    success: bool
    status: MeshStatus
    blocking_reason: Optional[str] = None
    patch_count: int = Field(ge=0)
    element_count: int = Field(ge=0)
    quality_gate_result: bool
    readiness: MeshReadiness


class MeshReport(BaseModel):
    """Complete mesh building report (primary artifact)"""
    case_id: int
    build_mode: MeshBuildMode
    started_at: datetime
    finished_at: datetime
    duration_seconds: float = Field(ge=0)
    config: MeshConfig
    build_record: MeshBuildRecord
    summary: MeshSummary
    quality_metrics: MeshQualityMetrics
    patch_map_path: str
    raw_mesh_path: str
    converted_mesh_path: Optional[str] = None
    build_log_path: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
