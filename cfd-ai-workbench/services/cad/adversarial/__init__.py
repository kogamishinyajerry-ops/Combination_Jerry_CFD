"""
CAD 对抗防御模块

提供几何修复、容差适配、特征清理等防御机制。
"""

from .defenses import (
    DefenseResult,
    GeometryHealer,
    ToleranceAdapter,
    FeatureCleaner,
    RobustProcessor,
    create_robust_processor,
    heal_geometry,
)

__all__ = [
    "DefenseResult",
    "GeometryHealer",
    "ToleranceAdapter",
    "FeatureCleaner",
    "RobustProcessor",
    "create_robust_processor",
    "heal_geometry",
]
