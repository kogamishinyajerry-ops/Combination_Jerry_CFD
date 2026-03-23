"""
Mesh Builder Constants

Defines constants for mesh building, quality thresholds, and artifact types.
"""

from enum import Enum
from typing import Dict, Any


# =============================================================================
# Artifact Types
# =============================================================================

class MeshArtifactType(str, Enum):
    """Artifact types produced by mesh builder"""
    RAW_MESH = "mesh_raw"                    # Raw mesh file (.msh)
    CONVERTED_MESH = "mesh_converted"        # OpenFOAM mesh (polyMesh/)
    MESH_REPORT = "mesh_report"              # mesh_report.json
    MESH_QUALITY = "mesh_quality"            # mesh_quality.json (extracted from report)
    PATCH_MAP = "patch_map"                  # patch_map.json
    MESH_BUILD_LOG = "mesh_build_log"        # mesh_build_log.json
    MESH_CONFIG = "mesh_config"              # mesh_config_snapshot.json


# =============================================================================
# Quality Thresholds (Conservative v1 values)
# =============================================================================

class QualityThresholds:
    """
    Conservative quality thresholds for v1 mesh evaluation.

    These are designed to catch obviously bad meshes without being
    overly restrictive. Will be refined in future versions based on
    real-world usage.
    """
    # Minimum acceptable element quality (0-1 scale)
    MIN_ELEMENT_QUALITY = 0.1  # Very permissive for v1

    # Target average quality
    TARGET_AVG_QUALITY = 0.5

    # Maximum allowed invalid elements
    MAX_INVALID_ELEMENTS = 0  # Zero tolerance for v1

    # Minimum/maximum element counts
    MIN_ELEMENT_COUNT = 100
    MAX_ELEMENT_COUNT = 10_000_000  # 10 million

    # Minimum/maximum node counts
    MIN_NODE_COUNT = 50
    MAX_NODE_COUNT = 5_000_000  # 5 million

    # Maximum patches (sanity check)
    MAX_PATCH_COUNT = 1000

    # Volume regions (should be 1 for single-domain flow)
    EXPECTED_VOLUME_REGIONS = 1


# =============================================================================
# Gmsh Constants
# =============================================================================

class GmshConstants:
    """Gmsh-specific constants and settings"""

    # Gmsh algorithm types
    ALGORITHM_DELAUNAY = 1
    ALGORITHM_FRONTAL_DELAUNAY = 6  # Recommended for 3D
    ALGORITHM_FRONTAL = 9
    ALGORITHM_MMG3D = 7

    # Mesh element types
    ELEMENT_TYPE_TETRAHEDRON = 4  # 3D tetrahedral elements

    # Optimization algorithms
    OPTIMIZE_NONE = 0
    OPTIMIZE_MESH_NO_SWAP = 1
    OPTIMIZE_MESH = 2
    OPTIMIZE_FULL_NETGEN = 3  # Highest quality, slower

    # Default field values
    DEFAULT_MESH_SIZE = 1e-3
    DEFAULT_MIN_SIZE = 1e-4
    DEFAULT_MAX_SIZE = 1e-2

    # Tolerance
    DEFAULT_GEOMETRY_TOLERANCE = 1e-6


# =============================================================================
# Patch Classification Rules
# =============================================================================

class PatchClassificationRules:
    """
    Rules for classifying patches based on Step 3 boundary candidates.

    v1 uses simple heuristics. Future versions will use ML or user input.
    """
    # Confidence thresholds
    HIGH_CONFIDENCE = 0.9
    MEDIUM_CONFIDENCE = 0.7
    LOW_CONFIDENCE = 0.5

    # Surface area thresholds (for inlet/outlet detection)
    MIN_INLET_AREA = 1e-6  # m^2
    MIN_OUTLET_AREA = 1e-6  # m^2

    # Default patch naming
    INLET_PREFIX = "inlet"
    OUTLET_PREFIX = "outlet"
    WALL_PREFIX = "wall"
    SYMMETRY_PREFIX = "symmetry"


# =============================================================================
# Error Messages
# =============================================================================

class MeshErrorMessages:
    """Standardized error messages for mesh building failures"""

    # Geometry errors
    GEOMETRY_NOT_FOUND = "Fluid domain geometry not found or inaccessible"
    GEOMETRY_INVALID = "Fluid domain geometry is invalid or corrupted"
    GEOMETRY_EMPTY = "Fluid domain geometry is empty"

    # Meshing errors
    MESHING_FAILED = "Mesh generation failed"
    MESHING_TIMEOUT = "Mesh generation timed out"
    MESHING_MEMORY = "Mesh generation ran out of memory"

    # Quality errors
    QUALITY_FAILED = "Mesh quality check failed"
    TOO_MANY_INVALID = "Too many invalid elements in mesh"
    ELEMENT_COUNT_BAD = "Element count outside acceptable range"

    # Patch mapping errors
    PATCH_MAP_FAILED = "Patch map generation failed"
    NO_PATCHES_FOUND = "No boundary patches found in mesh"
    PATCH_MAPPING_INCOMPLETE = "Not all boundaries could be mapped to patches"

    # Configuration errors
    CONFIG_INVALID = "Mesh configuration is invalid"
    SIZE_RANGE_INVALID = "Mesh size range is invalid (min >= max)"


# =============================================================================
# State Transition Messages
# =============================================================================

class StateTransitionMessages:
    """Messages for state machine transitions"""

    # Success messages
    MESH_BUILD_SUCCESS = "Mesh built successfully"
    MESH_BUILD_PARTIAL = "Mesh built with quality warnings"

    # Failure messages
    MESH_BUILD_FAILED = "Mesh building failed"
    GEOMETRY_NOT_READY = "Geometry not ready for meshing"

    # Retry messages
    RETRY_WITH_DIFFERENT_CONFIG = "Consider trying different meshing parameters"
    RETRY_AFTER_GEOMETRY_REPAIR = "Consider repairing geometry before re-meshing"


# =============================================================================
# Metadata Keys
# =============================================================================

class MeshMetadataKeys:
    """Keys for mesh metadata dictionary"""

    VERSION = "mesh_builder_version"
    GIT_COMMIT = "git_commit"
    BUILD_TIME = "build_time"
    BUILDER_VERSION = "builder_version"
    QUALITY_THRESHOLD_VERSION = "quality_threshold_version"
    PATCH_MAPPING_METHOD = "patch_mapping_method"
