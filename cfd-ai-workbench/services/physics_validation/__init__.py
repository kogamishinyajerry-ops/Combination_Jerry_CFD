"""Physics validation service — post-numerics physical plausibility QA."""

from .schemas import (
    PhysicsValidationStatus,
    MassBalanceMetrics,
    ForceCoefficientMetrics,
    BoundaryConsistencyMetrics,
    NonPhysicalMarkerMetrics,
    PhysicsValidationThresholds,
    PhysicsCheckResult,
    PhysicsValidationSummary,
    PhysicsValidationReport,
)
from .config import PhysicsValidationConfig
from .service import PhysicsValidationService

__all__ = [
    "PhysicsValidationStatus",
    "MassBalanceMetrics",
    "ForceCoefficientMetrics",
    "BoundaryConsistencyMetrics",
    "NonPhysicalMarkerMetrics",
    "PhysicsValidationThresholds",
    "PhysicsCheckResult",
    "PhysicsValidationSummary",
    "PhysicsValidationReport",
    "PhysicsValidationConfig",
    "PhysicsValidationService",
]
