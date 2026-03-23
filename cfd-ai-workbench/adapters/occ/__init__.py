# OpenCASCADE adapter package
from .loader import load_shape, get_file_info
from .topology import GeometryAnalyzer
from .export import save_shape, save_shapes_separate, get_shape_info
from .healing import ShapeHealer, validate_shape, HealingResult
from .booleans import BooleanOperations, BooleanOpType, BooleanResult, cut_solid_from_box, fuse_shapes
from .domain_ops import (
    ExternalFlowBuilder,
    InternalFlowBuilder,
    BoundaryFace,
    DomainResult,
    DomainBuildError,
    classify_boundary_candidate,
)

__all__ = [
    # Loader
    "load_shape",
    "get_file_info",
    # Topology
    "GeometryAnalyzer",
    # Export
    "save_shape",
    "save_shapes_separate",
    "get_shape_info",
    # Healing
    "ShapeHealer",
    "validate_shape",
    "HealingResult",
    # Booleans
    "BooleanOperations",
    "BooleanOpType",
    "BooleanResult",
    "cut_solid_from_box",
    "fuse_shapes",
    # Domain ops
    "ExternalFlowBuilder",
    "InternalFlowBuilder",
    "BoundaryFace",
    "DomainResult",
    "DomainBuildError",
    "classify_boundary_candidate",
]
