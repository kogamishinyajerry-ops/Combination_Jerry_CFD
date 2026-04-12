"""
Thermal Boundary Conditions (Phase G.2)

Defines thermal boundary conditions for analysis.

Features:
1. Convection boundary conditions
2. Radiation boundary conditions
3. Fixed temperature conditions
4. Heat flux conditions
5. Adiabatic conditions

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple


class BCType(Enum):
    """Types of boundary conditions"""
    TEMPERATURE = "temperature"
    CONVECTION = "convection"
    RADIATION = "radiation"
    HEAT_FLUX = "heat_flux"
    ADIABATIC = "adiabatic"


class ThermalBoundaryCondition(ABC):
    """Base class for thermal boundary conditions"""

    def __init__(self, name: str, face_ids: Optional[list] = None):
        self.name = name
        self.face_ids = face_ids or []
        self.bc_type = BCType.TEMPERATURE

    @abstractmethod
    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        """
        Calculate heat flux at the boundary.

        Args:
            wall_temperature: Surface temperature (K)
            ambient_conditions: Ambient conditions dict

        Returns:
            Heat flux (W/m², positive = into surface)
        """
        pass

    @abstractmethod
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        pass


@dataclass
class FixedTempBC(ThermalBoundaryCondition):
    """Fixed temperature boundary condition"""

    temperature: float = 293.15  # K (20°C)

    def __init__(self, name: str, temperature: float, face_ids: Optional[list] = None):
        super().__init__(name, face_ids)
        self.temperature = temperature
        self.bc_type = BCType.TEMPERATURE

    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        # For fixed temperature, heat flux is determined by energy balance
        # This is a simplified representation
        return 0.0  # Temperature is prescribed, flux is calculated

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "temperature",
            "temperature": self.temperature,
            "face_ids": self.face_ids,
        }


@dataclass
class ConvectionBC(ThermalBoundaryCondition):
    """Convection boundary condition"""

    h: float = 50.0  # Heat transfer coefficient (W/(m²·K))
    t_ambient: float = 288.15  # Ambient temperature (K)

    def __init__(
        self,
        name: str,
        h: float,
        t_ambient: float,
        face_ids: Optional[list] = None,
    ):
        super().__init__(name, face_ids)
        self.h = h
        self.t_ambient = t_ambient
        self.bc_type = BCType.CONVECTION

    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        """q = h * (T_ambient - T_wall)"""
        t_amb = ambient_conditions.get("temperature", self.t_ambient)
        return self.h * (t_amb - wall_temperature)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "convection",
            "h": self.h,
            "t_ambient": self.t_ambient,
            "face_ids": self.face_ids,
        }


class ForcedConvectionBC(ConvectionBC):
    """Forced convection with velocity-dependent heat transfer coefficient"""

    velocity: float = 0.0  # Flow velocity (m/s)
    reference_length: float = 1.0  # Characteristic length (m)

    def __init__(
        self,
        name: str,
        velocity: float,
        t_ambient: float,
        reference_length: float = 1.0,
        face_ids: Optional[list] = None,
    ):
        # Calculate heat transfer coefficient from flow conditions
        h = self._calculate_h(velocity, reference_length)
        super().__init__(name, h, t_ambient, face_ids)
        self.velocity = velocity
        self.reference_length = reference_length

    def _calculate_h(self, velocity: float, length: float) -> float:
        """
        Calculate heat transfer coefficient for external flow.

        Using Nusselt number correlation for flat plate:
        Nu = 0.664 * Re^(1/2) * Pr^(1/3)  (laminar)
        Nu = 0.037 * Re^(4/5) * Pr^(1/3)  (turbulent)

        h = Nu * k / L
        """
        if velocity < 0.1:
            return 10.0  # Natural convection

        # Air properties at standard conditions
        k = 0.026  # W/(m·K)
        nu = 1.5e-5  # m²/s (kinematic viscosity)
        pr = 0.71  # Prandtl number

        # Reynolds number
        re = velocity * length / nu

        if re < 5e5:  # Laminar
            nu_num = 0.664 * (re ** 0.5) * (pr ** (1/3))
        else:  # Turbulent
            nu_num = 0.037 * (re ** 0.8) * (pr ** (1/3))

        h = nu_num * k / length
        return max(h, 10)  # Minimum h for stability


@dataclass
class RadiationBC(ThermalBoundaryCondition):
    """Radiation boundary condition"""

    emissivity: float = 0.8  # Surface emissivity (0-1)
    t_surroundings: float = 288.15  # Surroundings temperature (K)

    def __init__(
        self,
        name: str,
        emissivity: float,
        t_surroundings: float,
        face_ids: Optional[list] = None,
    ):
        super().__init__(name, face_ids)
        self.emissivity = emissivity
        self.t_surroundings = t_surroundings
        self.bc_type = BCType.RADIATION
        self.stefan_boltzmann = 5.67e-8  # W/(m²·K⁴)

    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        """q = εσ(T_surr⁴ - T_wall⁴)"""
        t_surr = ambient_conditions.get("temperature", self.t_surroundings)
        q = self.emissivity * self.stefan_boltzmann * (t_surr**4 - wall_temperature**4)
        return q

    def get_linearized_coefficient(self, wall_temperature: float) -> float:
        """
        Get linearized radiation coefficient for iteration.

        h_rad = 4εσT³
        """
        return 4 * self.emissivity * self.stefan_boltzmann * wall_temperature**3

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "radiation",
            "emissivity": self.emissivity,
            "t_surroundings": self.t_surroundings,
            "face_ids": self.face_ids,
        }


@dataclass
class HeatFluxBC(ThermalBoundaryCondition):
    """Prescribed heat flux boundary condition"""

    flux: float = 0.0  # Heat flux (W/m², positive = into surface)

    def __init__(self, name: str, flux: float, face_ids: Optional[list] = None):
        super().__init__(name, face_ids)
        self.flux = flux
        self.bc_type = BCType.HEAT_FLUX

    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        return self.flux

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "heat_flux",
            "flux": self.flux,
            "face_ids": self.face_ids,
        }


@dataclass
class AdiabaticBC(ThermalBoundaryCondition):
    """Adiabatic (insulated) boundary condition"""

    def __init__(self, name: str, face_ids: Optional[list] = None):
        super().__init__(name, face_ids)
        self.bc_type = BCType.ADIABATIC

    def get_heat_flux(self, wall_temperature: float, ambient_conditions: Dict[str, float]) -> float:
        return 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "adiabatic",
            "face_ids": self.face_ids,
        }


class BoundaryConditionManager:
    """Manages multiple boundary conditions for thermal analysis"""

    def __init__(self):
        self.boundary_conditions: Dict[str, ThermalBoundaryCondition] = {}

    def add_bc(self, bc: ThermalBoundaryCondition) -> None:
        """Add a boundary condition"""
        self.boundary_conditions[bc.name] = bc

    def get_bc(self, name: str) -> Optional[ThermalBoundaryCondition]:
        """Get a boundary condition by name"""
        return self.boundary_conditions.get(name)

    def get_bc_for_face(self, face_id: str) -> Optional[ThermalBoundaryCondition]:
        """Get the boundary condition for a specific face"""
        for bc in self.boundary_conditions.values():
            if face_id in bc.face_ids:
                return bc
        return None

    def get_all_bcs(self) -> list:
        """Get all boundary conditions"""
        return list(self.boundary_conditions.values())

    def remove_bc(self, name: str) -> bool:
        """Remove a boundary condition"""
        if name in self.boundary_conditions:
            del self.boundary_conditions[name]
            return True
        return False

    def to_dict(self) -> Dict[str, Dict[str, Any]]:
        """Convert all boundary conditions to dictionary"""
        return {
            name: bc.to_dict()
            for name, bc in self.boundary_conditions.items()
        }


def create_standard_aircraft_bcs() -> BoundaryConditionManager:
    """
    Create standard boundary conditions for aircraft thermal analysis.

    Returns:
        BoundaryConditionManager with standard aircraft BCs
    """
    manager = BoundaryConditionManager()

    # External skin - forced convection (cruise)
    manager.add_bc(ForcedConvectionBC(
        name="external_skin_cruise",
        velocity=250,  # m/s (Mach 0.8 at altitude)
        t_ambient=216.65,  # K (stratosphere)
        reference_length=2.5,  # Mean aerodynamic chord
    ))

    # Internal structure - natural convection
    manager.add_bc(ConvectionBC(
        name="internal_structure",
        h=10,  # W/(m²·K) - natural convection
        t_ambient=293.15,  # K (cabin temperature)
    ))

    # Engine nacelle - high heat flux
    manager.add_bc(ConvectionBC(
        name="engine_nacelle",
        h=500,  # W/(m²·K) - high velocity flow
        t_ambient=800,  # K (hot engine bay)
    ))

    # Leading edge - aerodynamic heating
    manager.add_bc(ForcedConvectionBC(
        name="leading_edge",
        velocity=280,  # m/s
        t_ambient=230,
        reference_length=0.5,
    ))

    return manager
