"""
Mesh Builder Constants
"""

from enum import Enum


class MeshArtifactType(str, Enum):
    """Artifact types produced by mesh builder"""
    RAW_MESH = "mesh_raw"
    CONVERTED_MESH = "mesh_converted"
    MESH_REPORT = "mesh_report"
    MESH_QUALITY = "mesh_quality"
    PATCH_MAP = "patch_map"
    MESH_BUILD_LOG = "mesh_build_log"
    MESH_CONFIG = "mesh_config"


class QualityThresholds:
    """
    Conservative quality thresholds for v1 mesh evaluation.

    v1 uses conservative values to catch obviously bad meshes.
    """
    MIN_ELEMENT_QUALITY = 0.1
    TARGET_AVG_QUALITY = 0.5
    MAX_INVALID_ELEMENTS = 0
    MIN_ELEMENT_COUNT = 100
    MAX_ELEMENT_COUNT = 10_000_000
    MIN_NODE_COUNT = 50
    MAX_NODE_COUNT = 5_000_000
    MAX_PATCH_COUNT = 1000
    EXPECTED_VOLUME_REGIONS = 1


class GmshConstants:
    """Gmsh-specific constants"""
    ALGORITHM_DELAUNAY = 1
    ALGORITHM_FRONTAL_DELAUNAY = 6
    ALGORITHM_FRONTAL = 9
    ALGORITHM_MMG3D = 7
    ELEMENT_TYPE_TETRAHEDRON = 4
    OPTIMIZE_NONE = 0
    OPTIMIZE_MESH_NO_SWAP = 1
    OPTIMIZE_MESH = 2
    OPTIMIZE_FULL_NETGEN = 3
    DEFAULT_MESH_SIZE = 1e-3
    DEFAULT_MIN_SIZE = 1e-4
    DEFAULT_MAX_SIZE = 1e-2
    DEFAULT_GEOMETRY_TOLERANCE = 1e-6


class PatchClassificationRules:
    """Rules for classifying patches based on Step 3 boundary candidates"""
    HIGH_CONFIDENCE = 0.9
    MEDIUM_CONFIDENCE = 0.7
    LOW_CONFIDENCE = 0.5
    MIN_INLET_AREA = 1e-6
    MIN_OUTLET_AREA = 1e-6
    INLET_PREFIX = "inlet"
    OUTLET_PREFIX = "outlet"
    WALL_PREFIX = "wall"
    SYMMETRY_PREFIX = "symmetry"


class MeshErrorMessages:
    """Standardized error messages for mesh building failures"""
    GEOMETRY_NOT_FOUND = "Fluid domain geometry not found or inaccessible"
    GEOMETRY_INVALID = "Fluid domain geometry is invalid or corrupted"
    GEOMETRY_EMPTY = "Fluid domain geometry is empty"
    MESHING_FAILED = "Mesh generation failed"
    MESHING_TIMEOUT = "Mesh generation timed out"
    MESHING_MEMORY = "Mesh generation ran out of memory"
    QUALITY_FAILED = "Mesh quality check failed"
    TOO_MANY_INVALID = "Too many invalid elements in mesh"
    ELEMENT_COUNT_BAD = "Element count outside acceptable range"
    PATCH_MAP_FAILED = "Patch map generation failed"
    NO_PATCHES_FOUND = "No boundary patches found in mesh"
    PATCH_MAPPING_INCOMPLETE = "Not all boundaries could be mapped to patches"
    CONFIG_INVALID = "Mesh configuration is invalid"
    SIZE_RANGE_INVALID = "Mesh size range is invalid (min >= max)"


class StateTransitionMessages:
    """Messages for state machine transitions"""
    MESH_BUILD_SUCCESS = "Mesh built successfully"
    MESH_BUILD_PARTIAL = "Mesh built with quality warnings"
    MESH_BUILD_FAILED = "Mesh building failed"
    GEOMETRY_NOT_READY = "Geometry not ready for meshing"
    RETRY_WITH_DIFFERENT_CONFIG = "Consider trying different meshing parameters"
    RETRY_AFTER_GEOMETRY_REPAIR = "Consider repairing geometry before re-meshing"


class MeshMetadataKeys:
    """Keys for mesh metadata dictionary"""
    VERSION = "mesh_builder_version"
    GIT_COMMIT = "git_commit"
    BUILD_TIME = "build_time"
    BUILDER_VERSION = "builder_version"
    QUALITY_THRESHOLD_VERSION = "quality_threshold_version"
    PATCH_MAPPING_METHOD = "patch_mapping_method"
