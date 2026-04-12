"""
CAD Semantic Parser Service

Provides deep CAD geometry analysis using OpenCASCADE (via cadquery):
- STEP/IGES file parsing
- Topological analysis (faces, edges, vertices)
- Geometric analysis (curvatures, areas, volumes)
- Airfoil feature recognition
- Aircraft component recognition
- Control surface detection (Phase F.2)

This is the core engine for Phase A.1: OpenCASCADE Integration
"""

from .parser import CADSemanticParser, parse_step_file, analyze_geometry
from .aircraft_components import (
    AircraftComponentType,
    AircraftAssembly,
    ComponentFeatures,
    FlowRegime,
    get_component_default_bc,
)
from .component_recognizer import ComponentRecognizer
from .control_surface_detector import (
    ControlSurfaceDetector,
    ControlSurfaceResult,
    HingeLine,
    detect_control_surfaces_from_geometry,
)

__all__ = [
    "CADSemanticParser",
    "parse_step_file",
    "analyze_geometry",
    # Aircraft components
    "AircraftComponentType",
    "AircraftAssembly",
    "ComponentFeatures",
    "FlowRegime",
    "get_component_default_bc",
    "ComponentRecognizer",
    # Control surface detection (Phase F.2)
    "ControlSurfaceDetector",
    "ControlSurfaceResult",
    "HingeLine",
    "detect_control_surfaces_from_geometry",
]
