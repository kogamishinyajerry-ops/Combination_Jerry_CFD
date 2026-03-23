"""
Quality Package

Provides mesh quality evaluation and readiness assessment.
"""

from .thresholds import (
    QualityThreshold,
    QualityThresholdRegistry,
    create_default_thresholds,
    create_conservative_thresholds,
    create_permissive_thresholds,
)
from .readiness import (
    assess_mesh_readiness,
    generate_patch_map_from_candidates,
    enhance_patch_map_with_gmsh,
)
from .evaluator import (
    MeshQualityEvaluator,
    evaluate_mesh_quality,
)

__all__ = [
    'QualityThreshold',
    'QualityThresholdRegistry',
    'create_default_thresholds',
    'create_conservative_thresholds',
    'create_permissive_thresholds',
    'assess_mesh_readiness',
    'generate_patch_map_from_candidates',
    'enhance_patch_map_with_gmsh',
    'MeshQualityEvaluator',
    'evaluate_mesh_quality',
]
