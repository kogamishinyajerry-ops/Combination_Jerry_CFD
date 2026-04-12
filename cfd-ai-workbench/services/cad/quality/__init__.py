"""
CAD 质量模块

提供几何质量评分和自动修复功能。
"""

from .scorer import (
    QualityGrade,
    QualityMetric,
    GeometryQualityScore,
    GeometryQualityScorer,
    get_quality_grade,
    score_geometry_quality,
)

from .pipeline import (
    RepairAction,
    RepairStep,
    RepairResult,
    AutoRepairPipeline,
    auto_repair_geometry,
)

__all__ = [
    # Scorer
    "QualityGrade",
    "QualityMetric",
    "GeometryQualityScore",
    "GeometryQualityScorer",
    "get_quality_grade",
    "score_geometry_quality",
    # Pipeline
    "RepairAction",
    "RepairStep",
    "RepairResult",
    "AutoRepairPipeline",
    "auto_repair_geometry",
]
