"""
Mesh Builder Service Package

Provides mesh building functionality using Gmsh (v1) and future snappyHexMesh support.
"""

from .service import MeshBuilderService
from .config import (
    MeshBuilderServiceConfig,
    GmshBuilderConfig,
    SnappyBuilderConfig,
    create_mesh_config,
    create_builder_config,
)
from .schemas import (
    MeshBuildMode,
    MeshStatus,
    MeshConfig,
    MeshBuildRecord,
    MeshQualityMetrics,
    PatchMap,
    PatchMapEntry,
    PatchType,
    CandidateType,
    MeshReadiness,
    MeshSummary,
    MeshReport,
)
from .builders import (
    BaseMeshBuilder,
    MeshBuildContext,
    MeshBuilderResult,
    MeshBuilderRegistry,
    GmshBuilder,
    SnappyBuilder,
)
from .quality import (
    QualityThresholdRegistry,
    MeshQualityEvaluator,
    assess_mesh_readiness,
    generate_patch_map_from_candidates,
)
from .exporters import (
    MeshExporter,
    PatchMapExporter,
    export_patch_map,
)
from .constants import (
    MeshArtifactType,
    QualityThresholds,
    GmshConstants,
    MeshErrorMessages,
)

__all__ = [
    # Service
    'MeshBuilderService',
    'MeshBuilderServiceConfig',

    # Config
    'GmshBuilderConfig',
    'SnappyBuilderConfig',
    'create_mesh_config',
    'create_builder_config',

    # Schemas
    'MeshBuildMode',
    'MeshStatus',
    'MeshConfig',
    'MeshBuildRecord',
    'MeshQualityMetrics',
    'PatchMap',
    'PatchMapEntry',
    'PatchType',
    'CandidateType',
    'MeshReadiness',
    'MeshSummary',
    'MeshReport',

    # Builders
    'BaseMeshBuilder',
    'MeshBuildContext',
    'MeshBuilderResult',
    'MeshBuilderRegistry',
    'GmshBuilder',
    'SnappyBuilder',

    # Quality
    'QualityThresholdRegistry',
    'MeshQualityEvaluator',
    'assess_mesh_readiness',
    'generate_patch_map_from_candidates',

    # Exporters
    'MeshExporter',
    'PatchMapExporter',
    'export_patch_map',

    # Constants
    'MeshArtifactType',
    'QualityThresholds',
    'GmshConstants',
    'MeshErrorMessages',
]
