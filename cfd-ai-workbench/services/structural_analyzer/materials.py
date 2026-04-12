"""
Aircraft Material Database (Phase G.1)

Comprehensive material properties for structural analysis:
- Aluminum alloys (2024, 7075, etc.)
- Titanium alloys (Ti-6Al-4V)
- Composites (Carbon fiber)
- Steel alloys
- Hierarchical material assignment based on component type

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class MaterialCategory(Enum):
    """Categories of aircraft materials"""
    ALUMINUM_ALLOY = "aluminum_alloy"
    TITANIUM_ALLOY = "titanium_alloy"
    COMPOSITE = "composite"
    STEEL_ALLOY = "steel_alloy"
    NICKEL_ALLOY = "nickel_alloy"


@dataclass
class MaterialProperties:
    """Structural material properties for FEM analysis"""

    # Identification (required)
    name: str
    designation: str  # e.g., "AA2024-T3"
    category: MaterialCategory

    # Elastic properties (required)
    elastic_modulus: float  # Young's modulus (Pa)
    poisson_ratio: float
    shear_modulus: float  # G (Pa)

    # Strength properties (required)
    yield_strength: float
    ultimate_strength: float

    # Thermal properties (required)
    thermal_expansion: float  # coefficient of thermal expansion (1/K)
    thermal_conductivity: float  # W/(m·K)
    specific_heat: float  # J/(kg·K)

    # Density (required)
    density: float  # kg/m³

    # Safety factors (required)
    safety_factor: float = 1.5

    # Optional strength properties
    fatigue_limit: Optional[float] = None
    allowable_tension: Optional[float] = None
    allowable_compression: Optional[float] = None
    allowable_shear: Optional[float] = None

    def get_allowable_tensile_stress(self) -> float:
        """Get allowable tensile stress with safety factor"""
        base = self.allowable_tension or self.yield_strength
        return base / self.safety_factor

    def get_allowable_shear_stress(self) -> float:
        """Get allowable shear stress with safety factor"""
        base = self.allowable_shear or (self.yield_strength * 0.577)  # von Mises
        return base / self.safety_factor


@dataclass
class AircraftMaterial:
    """Material assignment for an aircraft component"""

    material: MaterialProperties
    thickness: Optional[float] = None  # For shell elements
    orientation: Optional[Tuple[float, float, float]] = None  # Fiber direction for composites

    # For composites
    is_laminate: bool = False
    ply_count: int = 1
    layup_sequence: List[str] = field(default_factory=list)  # e.g., ["0", "45", "-45", "90"]


class MaterialDatabase:
    """
    Database of aircraft materials with smart material selection.

    Provides default materials for different aircraft components based on:
    - Structural requirements
    - Manufacturing considerations
    - Industry standards
    """

    def __init__(self):
        self.materials: Dict[str, MaterialProperties] = {}
        self._initialize_database()

    def _initialize_database(self):
        """Initialize the material database with common aircraft materials"""

        # Aluminum 2024-T3 (primary wing/fuselage skin material)
        al_2024_t3 = MaterialProperties(
            name="Aluminum 2024-T3",
            designation="AA2024-T3",
            category=MaterialCategory.ALUMINUM_ALLOY,
            elastic_modulus=73.1e9,  # Pa
            poisson_ratio=0.33,
            shear_modulus=28.0e9,
            yield_strength=345e6,  # Pa
            ultimate_strength=483e6,
            fatigue_limit=138e6,
            thermal_expansion=23.2e-6,
            thermal_conductivity=190,
            specific_heat=875,
            density=2780,
            allowable_tension=310e6,
            allowable_compression=290e6,
            allowable_shear=180e6,
            safety_factor=1.5,
        )

        # Aluminum 7075-T6 (high strength, used for heavily loaded structures)
        al_7075_t6 = MaterialProperties(
            name="Aluminum 7075-T6",
            designation="AA7075-T6",
            category=MaterialCategory.ALUMINUM_ALLOY,
            elastic_modulus=71.7e9,
            poisson_ratio=0.33,
            shear_modulus=26.9e9,
            yield_strength=503e6,
            ultimate_strength=572e6,
            fatigue_limit=159e6,
            thermal_expansion=23.6e-6,
            thermal_conductivity=130,
            specific_heat=960,
            density=2810,
            allowable_tension=450e6,
            allowable_compression=420e6,
            allowable_shear=260e6,
            safety_factor=1.5,
        )

        # Titanium Ti-6Al-4V (high temperature, heavily loaded components)
        ti_6al_4v = MaterialProperties(
            name="Titanium Ti-6Al-4V",
            designation="Ti-6Al-4V",
            category=MaterialCategory.TITANIUM_ALLOY,
            elastic_modulus=113.8e9,
            poisson_ratio=0.342,
            shear_modulus=44.0e9,
            yield_strength=880e6,
            ultimate_strength=950e6,
            fatigue_limit=483e6,
            thermal_expansion=9.0e-6,
            thermal_conductivity=6.7,
            specific_heat=526,
            density=4430,
            allowable_tension=820e6,
            allowable_compression=800e6,
            allowable_shear=480e6,
            safety_factor=1.5,
        )

        # Carbon Fiber Composite (modern aircraft structures)
        carbon_fiber_unidirectional = MaterialProperties(
            name="Carbon Fiber Unidirectional",
            designation="CF/EP Uni",
            category=MaterialCategory.COMPOSITE,
            elastic_modulus=140e9,  # E1 (fiber direction)
            poisson_ratio=0.3,
            shear_modulus=5.0e9,
            yield_strength=1500e6,  # Tensile strength in fiber direction
            ultimate_strength=1800e6,
            fatigue_limit=600e6,
            thermal_expansion=0.5e-6,  # Near zero in fiber direction
            thermal_conductivity=5.0,
            specific_heat=1200,
            density=1600,
            allowable_tension=1200e6,
            safety_factor=1.5,
        )

        # 300M Steel (landing gear)
        steel_300m = MaterialProperties(
            name="300M Steel",
            designation="300M",
            category=MaterialCategory.STEEL_ALLOY,
            elastic_modulus=200e9,
            poisson_ratio=0.29,
            shear_modulus=77.5e9,
            yield_strength=1600e6,
            ultimate_strength=1900e6,
            thermal_expansion=11.5e-6,
            thermal_conductivity=42,
            specific_heat=500,
            density=7850,
            allowable_tension=1400e6,
            allowable_compression=1400e6,
            allowable_shear=800e6,
            safety_factor=1.3,
        )

        # Inconel 718 (engine components)
        inconel_718 = MaterialProperties(
            name="Inconel 718",
            designation="IN718",
            category=MaterialCategory.NICKEL_ALLOY,
            elastic_modulus=200e9,
            poisson_ratio=0.29,
            shear_modulus=77.5e9,
            yield_strength=1100e6,
            ultimate_strength=1400e6,
            thermal_expansion=13.0e-6,
            thermal_conductivity=11.2,
            specific_heat=435,
            density=8190,
            allowable_tension=950e6,
            safety_factor=1.5,
        )

        # Add to database
        self.materials = {
            "al_2024_t3": al_2024_t3,
            "al_7075_t6": al_7075_t6,
            "ti_6al_4v": ti_6al_4v,
            "carbon_fiber": carbon_fiber_unidirectional,
            "steel_300m": steel_300m,
            "inconel_718": inconel_718,
        }

    def get_material(self, key: str) -> Optional[MaterialProperties]:
        """Get material by key"""
        return self.materials.get(key)

    def get_default_material_for_component(
        self,
        component_type: str,
    ) -> AircraftMaterial:
        """
        Get default material assignment for an aircraft component.

        Based on industry standard practices for material selection.
        """
        from services.cad_semantic_parser.aircraft_components import AircraftComponentType

        # Wing skins and primary structure
        if component_type in [
            AircraftComponentType.WING_MAIN,
            AircraftComponentType.WING_LE,
            AircraftComponentType.WING_TE,
        ]:
            return AircraftMaterial(
                material=self.materials["al_2024_t3"],
                thickness=0.002,  # 2mm skin
            )

        # Wing spar caps (highly loaded)
        if "spar" in component_type.lower() or component_type == AircraftComponentType.WING_MAIN:
            return AircraftMaterial(
                material=self.materials["al_7075_t6"],
            )

        # Fuselage skin
        if component_type in [
            AircraftComponentType.FUSELAGE,
            AircraftComponentType.FUSELAGE_NOSE,
            AircraftComponentType.FUSELAGE_TAIL_CONE,
        ]:
            return AircraftMaterial(
                material=self.materials["al_2024_t3"],
                thickness=0.0015,  # 1.5mm skin
            )

        # Tail surfaces
        if component_type in [
            AircraftComponentType.HORIZONTAL_STABILIZER,
            AircraftComponentType.VERTICAL_STABILIZER,
        ]:
            return AircraftMaterial(
                material=self.materials["al_7075_t6"],
                thickness=0.0015,
            )

        # Control surfaces (often composite)
        if component_type in [
            AircraftComponentType.FLAP_TE,
            AircraftComponentType.SLAT_LE,
            AircraftComponentType.AILERON,
            AircraftComponentType.ELEVATOR,
            AircraftComponentType.RUDDER,
            AircraftComponentType.SPOILER,
        ]:
            return AircraftMaterial(
                material=self.materials["carbon_fiber"],
                thickness=0.002,
                is_laminate=True,
                ply_count=4,
                layup_sequence=["0", "45", "-45", "90"],
            )

        # Landing gear (high strength steel)
        if component_type in [
            AircraftComponentType.LANDING_GEAR_STRUT,
            AircraftComponentType.LANDING_GEAR_WHEEL,
            AircraftComponentType.LANDING_GEAR_BAY,
            AircraftComponentType.DOOR_LANDING_GEAR,
        ]:
            return AircraftMaterial(
                material=self.materials["steel_300m"],
            )

        # Engine components (high temperature)
        if component_type in [
            AircraftComponentType.NACELLE,
            AircraftComponentType.INLET,
            AircraftComponentType.EXHAUST,
            AircraftComponentType.FAN_CASE,
        ]:
            return AircraftMaterial(
                material=self.materials["ti_6al_4v"],
            )

        # Propeller
        if component_type == AircraftComponentType.PROPELLER:
            return AircraftMaterial(
                material=self.materials["al_7075_t6"],
            )

        # Default: aluminum 2024
        return AircraftMaterial(
            material=self.materials["al_2024_t3"],
            thickness=0.002,
        )

    def list_materials(self) -> List[MaterialProperties]:
        """List all available materials"""
        return list(self.materials.values())


# Convenience functions
def get_material_database() -> MaterialDatabase:
    """Get the global material database instance"""
    return MaterialDatabase()


def assign_material_to_component(
    component_type: str,
    custom_material: Optional[str] = None,
) -> AircraftMaterial:
    """
    Assign material to an aircraft component.

    Args:
        component_type: The component type identifier
        custom_material: Optional custom material key

    Returns:
        AircraftMaterial assignment
    """
    db = get_material_database()

    if custom_material and custom_material in db.materials:
        return AircraftMaterial(material=db.materials[custom_material])

    return db.get_default_material_for_component(component_type)
