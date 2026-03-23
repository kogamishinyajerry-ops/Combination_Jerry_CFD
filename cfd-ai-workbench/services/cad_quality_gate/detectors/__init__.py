"""
CAD Quality Gate Detectors Package.

This package contains all quality detectors for CAD analysis.
"""

from .base import (
    BaseDetector,
    DetectorContext,
    DetectorMetadata,
    DetectionError,
    ShapeLoadError,
    GeometryTooComplexError,
)
from .registry import DetectorRegistry, register_detector

__all__ = [
    "BaseDetector",
    "DetectorContext",
    "DetectorMetadata",
    "DetectionError",
    "ShapeLoadError",
    "GeometryTooComplexError",
    "DetectorRegistry",
    "register_detector",
]

# Import all detectors to trigger registration
from . import non_manifold_detector
from . import open_edges_detector
from . import small_faces_detector
from . import duplicate_detector
from . import fluid_domain_gate
