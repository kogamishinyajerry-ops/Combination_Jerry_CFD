"""
Aircraft Component Taxonomy and Recognition

Comprehensive aircraft component definitions for semantic CAD parsing.
Supports airframe, propulsion, landing gear, and flight control surfaces.

Component Hierarchy:
├── Airframe
│   ├── Fuselage (body, nose, tail cone)
│   ├── Wing (main, horizontal stabilizer, vertical stabilizer)
│   ├── Canopy (cockpit glazing)
│   └── Tail cone (aft body)
├── Propulsion
│   ├── Nacelle (engine pod)
│   ├── Pylon (engine strut)
│   ├── Inlet (air intake)
│   └── Exhaust (nozzle)
├── Landing Gear
│   ├── Strut (main, nose, tail)
│   ├── Wheel (tire + axle)
│   └── Bay (gear well)
└── Flight Controls
    ├── Flap (trailing edge)
    ├── Slat (leading edge)
    ├── Spoiler (speed brakes)
    ├── Rudder (vertical)
    ├── Elevator (horizontal)
    └── Aileron (roll control)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class AircraftComponentType(Enum):
    """Enumeration of all recognizable aircraft components"""

    # Airframe
    FUSELAGE = "fuselage"
    FUSELAGE_NOSE = "fuselage_nose"
    FUSELAGE_TAIL_CONE = "fuselage_tail_cone"
    WING_MAIN = "wing_main"
    WING_LE = "wing_le"  # Leading edge
    WING_TE = "wing_te"  # Trailing edge
    HORIZONTAL_STABILIZER = "horizontal_stabilizer"
    VERTICAL_STABILIZER = "vertical_stabilizer"
    WINGLET = "winglet"
    CANOPY = "canopy"

    # Propulsion
    NACELLE = "nacelle"
    PYLON = "pylon"
    INLET = "inlet"
    EXHAUST = "exhaust"
    PROPELLER = "propeller"
    FAN_CASE = "fan_case"

    # Landing Gear
    LANDING_GEAR_STRUT = "landing_gear_strut"
    LANDING_GEAR_WHEEL = "landing_gear_wheel"
    LANDING_GEAR_BAY = "landing_gear_bay"
    DOOR_LANDING_GEAR = "door_landing_gear"

    # Flight Controls
    FLAP_TE = "flap_trailing_edge"
    FLAP_SLOTTED = "flap_slotted"
    SLAT_LE = "slat_leading_edge"
    SPOILER = "spoiler"
    RUDDER = "rudder"
    ELEVATOR = "elevator"
    AILERON = "aileron"

    # Unknown
    UNKNOWN = "unknown"


class FlowRegime(Enum):
    """Flow regime classification for boundary conditions"""
    SUBSONIC = "subsonic"
    TRANSONIC = "transonic"
    SUPERSONIC = "supersonic"
    HYPERSONIC = "hypersonic"


@dataclass
class ComponentFeatures:
    """Semantic features extracted from a component"""

    component_type: AircraftComponentType
    name: str

    # Geometric properties
    chord_length: Optional[float] = None  # For lifting surfaces
    span: Optional[float] = None  # For wing-like surfaces
    thickness_ratio: Optional[float] = None  # t/c for airfoils
    taper_ratio: Optional[float] = None
    sweep_angle: Optional[float] = None  # degrees
    dihedral_angle: Optional[float] = None  # degrees

    # Location in assembly
    centroid: Optional[Tuple[float, float, float]] = None
    bounding_box: Optional[Tuple[float, float, float, float, float, float]] = None  # xmin,ymin,zmin,xmax,ymax,zmax

    # Connection points (for detecting attachments)
    attached_to: List[str] = field(default_factory=list)  # Names of connected components
    fastener_points: List[Tuple[float, float, float]] = field(default_factory=list)

    # Component-specific parameters
    hinge_line: Optional[Tuple[Tuple[float, float, float], Tuple[float, float, float]]] = None
    deflection_range: Tuple[float, float] = (-30.0, 30.0)  # degrees

    # Physics parameters
    is_wetted_surface: bool = True
    is_control_surface: bool = False
    is_structural: bool = False

    # Confidence and metadata
    confidence: float = 0.0
    recognition_method: str = "topology"
    notes: List[str] = field(default_factory=list)


@dataclass
class AircraftAssembly:
    """Complete aircraft assembly with all recognized components"""

    name: str
    components: Dict[str, ComponentFeatures] = field(default_factory=dict)

    # Assembly-level properties
    overall_span: float = 0.0
    overall_length: float = 0.0
    overall_height: float = 0.0
    wing_area: float = 0.0  # Reference area for aerodynamics

    # Flight conditions
    cruise_mach: float = 0.0
    cruise_altitude: float = 0.0  # meters

    # Aerodynamic surfaces grouped by function
    lifting_surfaces: List[str] = field(default_factory=list)
    control_surfaces: List[str] = field(default_factory=list)
    propulsion_surfaces: List[str] = field(default_factory=list)
    structural_components: List[str] = field(default_factory=list)

    # Recognition quality
    recognition_coverage: float = 0.0  # % of components recognized
    recognition_confidence: float = 0.0

    def get_surface_by_type(self, comp_type: AircraftComponentType) -> List[ComponentFeatures]:
        """Get all components of a specific type"""
        return [c for c in self.components.values() if c.component_type == comp_type]

    def get_lifting_surface_names(self) -> List[str]:
        """Get names of all lifting surfaces"""
        lifting = []
        for name, comp in self.components.items():
            if comp.component_type in [
                AircraftComponentType.WING_MAIN,
                AircraftComponentType.HORIZONTAL_STABILIZER,
                AircraftComponentType.VERTICAL_STABILIZER,
                AircraftComponentType.WINGLET,
            ]:
                lifting.append(name)
        return lifting


@dataclass
class AerodynamicSurface:
    """Enhanced aerodynamic surface with full CFD parameters"""

    name: str
    component_type: AircraftComponentType

    # Airfoil geometry (required)
    chord: float
    thickness_chord_ratio: float

    # Planform geometry (required)
    area: float
    aspect_ratio: float
    taper_ratio: float
    sweep_angle: float
    dihedral_angle: float

    # Optional fields
    camber_line: Optional[str] = None  # NACA designation or profile type
    has_flap: bool = False
    flap_type: Optional[str] = None  # "single_slotted", "triple_slotted", "fowler"
    flap_span_fraction: Tuple[float, float] = (0.0, 1.0)  # start, end as fraction
    flap_chord_fraction: float = 0.25
    has_slat: bool = False
    slat_span_fraction: Tuple[float, float] = (0.0, 1.0)
    slat_chord_fraction: float = 0.15
    has_aileron: bool = False
    aileron_span_fraction: Tuple[float, float] = (0.7, 0.95)
    has_spars: bool = False
    spar_locations: Tuple[float, float] = (0.25, 0.70)  # as fraction of chord

    # CFD boundary conditions
    def get_inlet_bc(self, U_inf: float, AoA: float) -> Dict[str, Any]:
        """Generate inlet BC for this surface"""
        aoa_rad = math.radians(AoA)
        return {
            "type": "fixedValue",
            "value": f"({U_inf * math.cos(aoa_rad)} {U_inf * math.sin(aoa_rad)} 0)",
        }

    def get_wall_bc(self, is_flap_deflected: bool = False) -> Dict[str, Any]:
        """Generate wall BC for this surface"""
        if is_flap_deflected:
            return {"type": "movingWallVelocity", "value": "uniform (0 0 0)"}
        return {"type": "noSlip"}


# Recognition heuristics for each component type
COMPONENT_RECOGNITION_RULES = {
    AircraftComponentType.FUSELAGE: {
        "geometry_signatures": [
            "cylindrical_body",
            "tapered_cylinder",
            "ogival_nose",
            "boattail",
        ],
        "characteristic_ratios": {
            "length_diameter": (3.0, 15.0),  # Typical L/D for fuselage
            "nose_length_fraction": (0.08, 0.15),  # Nose as fraction of length
        },
        "topology_hints": ["closed_profiles", "axisymmetric", "streamlined"],
    },
    AircraftComponentType.NACELLE: {
        "geometry_signatures": [
            "cylindrical_pod",
            "annular_intake",
            "centrifugal_compressor",
            "axial_flow",
        ],
        "characteristic_ratios": {
            "length_diameter": (1.5, 5.0),
            "inlet_radius_fraction": (0.3, 0.5),
        },
        "topology_hints": ["internal_geometry", "hub_region", "shrouded"],
    },
    AircraftComponentType.HORIZONTAL_STABILIZER: {
        "geometry_signatures": [
            "symmetric_airfoil",
            "low_aspect_ratio",
            "cantilever",
            "tailed",
        ],
        "characteristic_ratios": {
            "aspect_ratio": (3.0, 8.0),
            "thickness_chord": (0.04, 0.12),
        },
        "topology_hints": ["symmetric", "small_chord", "rear_location"],
    },
    AircraftComponentType.VERTICAL_STABILIZER: {
        "geometry_signatures": [
            "symmetric_airfoil",
            "high_aspect_ratio",
            "single_fin",
            "twin_fins",
        ],
        "characteristic_ratios": {
            "aspect_ratio": (1.5, 5.0),
            "thickness_chord": (0.05, 0.15),
        },
        "topology_hints": ["vertical_orientation", " dorsal_fin"],
    },
    AircraftComponentType.LANDING_GEAR_STRUT: {
        "geometry_signatures": [
            "tubular_structure",
            "hydraulic_cylinder",
            "torque_scissors",
        ],
        "characteristic_ratios": {
            "length_diameter": (5.0, 20.0),
        },
        "topology_hints": ["articulated", "retractable", "door_geometry"],
    },
}


def get_component_default_bc(
    component: ComponentFeatures,
    flow_regime: FlowRegime,
    U_inf: float,
) -> Dict[str, Any]:
    """
    Generate default boundary conditions for a component based on its type.

    Args:
        component: The recognized component
        flow_regime: Subsonic, transonic, etc.
        U_inf: Free stream velocity (m/s)

    Returns:
        Dictionary suitable for OpenFOAM boundary conditions
    """
    comp_type = component.component_type

    # Base BC template
    bc = {
        "U": {},
        "p": {},
        "k": {},
        "omega": {} if flow_regime == FlowRegime.TRANSONIC else None,
    }

    # Landing gear - always treated as solid, no-slip
    if comp_type in [
        AircraftComponentType.LANDING_GEAR_STRUT,
        AircraftComponentType.LANDING_GEAR_WHEEL,
        AircraftComponentType.DOOR_LANDING_GEAR,
    ]:
        bc["U"]["wall"] = {"type": "noSlip"}
        bc["p"]["wall"] = {"type": "zeroGradient"}
        return bc

    # Propulsive surfaces
    if comp_type in [AircraftComponentType.NACELLE, AircraftComponentType.INLET, AircraftComponentType.EXHAUST]:
        if comp_type == AircraftComponentType.EXHAUST:
            # Hot exhaust
            bc["U"]["inlet"] = {"type": "fixedValue", "value": f"(0 0 {U_inf * 1.5})"}
            bc["T"] = {"inlet": {"type": "fixedValue", "value": "800"}}  # Temperature
        else:
            # Air inlet
            bc["U"]["inlet"] = {"type": "fixedValue", "value": f"({U_inf} 0 0)"}
        bc["p"]["outlet"] = {"type": "zeroGradient"}
        return bc

    # Lifting surfaces and control surfaces - aerodynamic BCs
    if comp_type in [
        AircraftComponentType.WING_MAIN,
        AircraftComponentType.HORIZONTAL_STABILIZER,
        AircraftComponentType.VERTICAL_STABILIZER,
        AircraftComponentType.WINGLET,
        AircraftComponentType.FLAP_TE,
        AircraftComponentType.FLAP_SLOTTED,
        AircraftComponentType.SLAT_LE,
        AircraftComponentType.SPOILER,
        AircraftComponentType.RUDDER,
        AircraftComponentType.ELEVATOR,
        AircraftComponentType.AILERON,
    ]:
        bc["U"]["inlet"] = {"type": "fixedValue", "value": f"({U_inf} 0 0)"}
        bc["U"]["wall"] = {"type": "noSlip"}
        bc["p"]["inlet"] = {"type": "zeroGradient"} if flow_regime == FlowRegime.SUPERSONIC else {"type": "farfieldPressure"}
        bc["p"]["outlet"] = {"type": "fixedValue", "value": 101325}
        bc["k"]["inlet"] = {"type": "fixedValue", "value": "(0.001 0 0 0)"}
        bc["omega"]["inlet"] = {"type": "fixedValue", "value": "(400 0 0 0)"}
        return bc

    # Canopy - transparent, treat as smooth wall
    if comp_type == AircraftComponentType.CANOPY:
        bc["U"]["wall"] = {"type": "noSlip"}
        bc["p"]["wall"] = {"type": "zeroGradient"}
        return bc

    # Fuselage - standard wall
    if comp_type == AircraftComponentType.FUSELAGE:
        bc["U"]["wall"] = {"type": "noSlip"}
        bc["p"]["wall"] = {"type": "zeroGradient"}
        return bc

    # Default wall
    bc["U"]["wall"] = {"type": "noSlip"}
    bc["p"]["wall"] = {"type": "zeroGradient"}
    return bc
