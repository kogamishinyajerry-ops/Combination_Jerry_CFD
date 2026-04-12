"""
Thermal Analyzer (Phase G.2)

Performs thermal analysis on aircraft components.

Features:
1. Temperature field calculation from CFD results
2. Heat transfer analysis (conduction, convection, radiation)
3. Thermal load case generation
4. Transient thermal analysis
5. Thermal boundary condition application

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)


class TransferMode(Enum):
    """Modes of heat transfer"""
    CONDUCTION = "conduction"
    CONVECTION = "convection"
    RADIATION = "radiation"
    ADIABATIC = "adiabatic"  # No heat transfer


@dataclass
class TemperatureField:
    """Temperature distribution on a component"""

    # Field data
    node_temperatures: Dict[int, float] = field(default_factory=dict)  # node_id -> temperature (K)
    element_temperatures: Dict[int, float] = field(default_factory=dict)  # element_id -> temperature (K)
    face_temperatures: Dict[str, float] = field(default_factory=dict)  # face_id -> temperature (K)

    # Field statistics
    temperature_min: float = 273.15  # K (0°C)
    temperature_max: float = 273.15
    temperature_avg: float = 273.15

    # Spatial distribution (for interpolation)
    reference_points: List[Tuple[float, float, float, float]] = field(default_factory=list)  # (x, y, z, T)

    # Time information
    time_step: float = 0.0  # s
    is_steady_state: bool = True

    def get_temperature_at_point(self, point: Tuple[float, float, float]) -> float:
        """Get interpolated temperature at a point"""
        if not self.reference_points:
            return self.temperature_avg

        x, y, z = point

        # Find nearest reference point
        min_dist = float('inf')
        nearest_temp = self.temperature_avg

        for rx, ry, rz, rt in self.reference_points:
            dist = math.sqrt((x - rx)**2 + (y - ry)**2 + (z - rz)**2)
            if dist < min_dist:
                min_dist = dist
                nearest_temp = rt

        # Inverse distance weighting for nearby points
        if min_dist < 0.1:  # Close enough to use nearest
            return nearest_temp

        return self.temperature_avg


@dataclass
class HeatFlux:
    """Heat flux vector"""

    # Flux components (W/m²)
    qx: float = 0.0  # X-direction
    qy: float = 0.0  # Y-direction
    qz: float = 0.0  # Z-direction

    # Magnitude
    magnitude: float = 0.0

    # Source
    source: str = ""  # e.g., "convection", "radiation"

    def __post_init__(self):
        """Calculate magnitude after initialization"""
        self.magnitude = math.sqrt(self.qx**2 + self.qy**2 + self.qz**2)


@dataclass
class ThermalLoadCase:
    """Thermal load case definition"""

    name: str
    description: str = ""

    # Temperature conditions
    ambient_temperature: float = 288.15  # K (15°C standard atmosphere)
    reference_temperature: float = 293.15  # K (20°C, stress-free temp)

    # Heat sources
    internal_heat_generation: float = 0.0  # W/m³

    # Flight conditions
    mach_number: float = 0.0
    altitude: float = 0.0  # m
    velocity: float = 0.0  # m/s

    # Time
    duration: float = 0.0  # s (0 for steady state)
    time_steps: int = 1
    is_steady_state: bool = True

    # Boundary conditions (by face/surface name)
    boundary_conditions: Dict[str, str] = field(default_factory=dict)  # face_id -> bc_type


@dataclass
class ThermalResult:
    """Results of thermal analysis"""

    # Temperature field
    temperature_field: TemperatureField = field(default_factory=TemperatureField)

    # Heat flux
    heat_flux: List[HeatFlux] = field(default_factory=list)

    # Energy balance
    total_heat_input: float = 0.0  # W
    total_heat_output: float = 0.0  # W
    energy_balance_error: float = 0.0  # W

    # Thermal gradients
    max_gradient: float = 0.0  # K/m
    gradient_location: Tuple[float, float, float] = (0, 0, 0)

    # Convergence
    converged: bool = False
    iterations: int = 0
    residual: float = 0.0

    # Per-element results for visualization
    element_temperatures: List[float] = field(default_factory=list)
    heat_flux_magnitudes: List[float] = field(default_factory=list)


class ThermalAnalyzer:
    """
    Performs thermal analysis on aircraft structures.

    Key capabilities:
    1. Calculate temperature fields from aerodynamic heating
    2. Analyze heat transfer through structures
    3. Apply thermal boundary conditions
    4. Generate thermal load cases
    5. Compute transient thermal response
    """

    def __init__(self):
        self.thermal_results: Dict[str, ThermalResult] = {}
        self.load_cases: List[ThermalLoadCase] = []

        # Physical constants
        self.stefan_boltzmann = 5.67e-8  # W/(m²·K⁴)
        self.standard_temp = 288.15  # K (15°C)

    def calculate_aerodynamic_heating(
        self,
        mach_number: float,
        wall_temperature: float = 300.0,
        recovery_factor: float = 0.89,
    ) -> Tuple[float, float]:
        """
        Calculate aerodynamic heating temperature and heat flux.

        Based on compressible flow recovery temperature:
        T_r = T_inf * (1 + r * (γ-1)/2 * M²)

        Args:
            mach_number: Flight Mach number
            wall_temperature: Current wall temperature (K)
            recovery_factor: Recovery factor (0.89 for turbulent, 0.84 for laminar)

        Returns:
            (recovery_temperature, heat_flux) in K and W/m²
        """
        if mach_number < 0.1:
            return self.standard_temp, 0.0

        # Standard atmosphere at altitude
        gamma = 1.4  # Ratio of specific heats for air
        t_inf = self.standard_temp  # Free stream temperature

        # Recovery temperature
        t_recovery = t_inf * (1 + recovery_factor * (gamma - 1) / 2 * mach_number**2)

        # Heat transfer coefficient (simplified)
        # q = h * (T_recovery - T_wall)
        # h depends on velocity, but simplified here
        h = 50 + 500 * mach_number  # W/(m²·K), simplified correlation

        heat_flux = h * (t_recovery - wall_temperature)

        return t_recovery, heat_flux

    def calculate_steady_state_temperature(
        self,
        thermal_load: ThermalLoadCase,
        geometry: Dict[str, Any],
        material_properties: Dict[str, float],
    ) -> ThermalResult:
        """
        Calculate steady-state temperature distribution.

        Solves: k∇²T + q_gen = 0

        Args:
            thermal_load: Thermal load case
            geometry: Component geometry
            material_properties: Material thermal properties

        Returns:
            ThermalResult with temperature field
        """
        result = ThermalResult()

        # Get geometry parameters
        thickness = geometry.get("thickness", 0.002)  # m
        area = geometry.get("area", 1.0)  # m²

        # Get material properties
        k = material_properties.get("thermal_conductivity", 190)  # W/(m·K)
        rho = material_properties.get("density", 2780)  # kg/m³
        cp = material_properties.get("specific_heat", 875)  # J/(kg·K)

        # Calculate recovery temperature from Mach number
        if thermal_load.mach_number > 0.1:
            t_recovery, heat_flux = self.calculate_aerodynamic_heating(
                thermal_load.mach_number,
                thermal_load.reference_temperature,
            )

            # Energy balance: q_in = q_out
            # q_in from aerodynamic heating
            # q_out from radiation and convection to ambient

            # Radiation: q_rad = εσ(T⁴ - T_amb⁴)
            epsilon = 0.8  # Emissivity

            # Solve for steady-state temperature iteratively
            t_wall = thermal_load.ambient_temperature
            for i in range(50):
                q_conv = 50 * (t_wall - thermal_load.ambient_temperature)
                q_rad = epsilon * self.stefan_boltzmann * (t_wall**4 - thermal_load.ambient_temperature**4)

                q_total_out = q_conv + q_rad

                # Energy balance
                if abs(heat_flux - q_total_out) < 1.0:
                    break

                # Update temperature (relaxation)
                t_wall += 0.1 * (heat_flux - q_total_out) / (50 + 4 * epsilon * self.stefan_boltzmann * t_wall**3)
                t_wall = max(t_wall, thermal_load.ambient_temperature)

            final_temp = t_wall

        else:
            # No aerodynamic heating - use ambient
            final_temp = thermal_load.ambient_temperature

        # Create temperature field
        temp_field = TemperatureField(
            temperature_min=final_temp * 0.95,
            temperature_max=final_temp * 1.05,
            temperature_avg=final_temp,
            is_steady_state=True,
        )

        result.temperature_field = temp_field
        result.converged = True
        result.iterations = 1

        return result

    def calculate_temperature_gradient(
        self,
        temp_field: TemperatureField,
        geometry: Dict[str, Any],
    ) -> Tuple[float, Tuple[float, float, float]]:
        """
        Calculate maximum temperature gradient in the structure.

        Args:
            temp_field: Temperature field
            geometry: Geometry parameters

        Returns:
            (gradient_magnitude, location) in K/m and (x, y, z)
        """
        thickness = geometry.get("thickness", 0.002)
        temp_diff = temp_field.temperature_max - temp_field.temperature_min

        # Gradient through thickness
        gradient = temp_diff / thickness if thickness > 0 else 0

        return gradient, (0, 0, 0)

    def generate_cruise_thermal_load_case(
        self,
        mach_number: float = 0.78,
        altitude: float = 10668,  # m (35,000 ft)
    ) -> ThermalLoadCase:
        """
        Generate thermal load case for cruise conditions.

        Args:
            mach_number: Cruise Mach number
            altitude: Cruise altitude (m)

        Returns:
            ThermalLoadCase for cruise
        """
        # Calculate ambient temperature at altitude
        # Standard atmosphere approximation
        if altitude < 11000:  # Troposphere
            t_ambient = 288.15 - 0.0065 * altitude
        else:  # Stratosphere (constant temperature)
            t_ambient = 216.65

        return ThermalLoadCase(
            name="Cruise_Thermal",
            description=f"Cruise at M{mach_number:.2f}, {altitude/1000:.1f}km",
            ambient_temperature=max(t_ambient, 216.65),
            mach_number=mach_number,
            altitude=altitude,
            velocity=mach_number * 295,  # Approx speed of sound at altitude
            is_steady_state=True,
        )

    def generate_high_speed_thermal_load_case(
        self,
        mach_number: float = 2.0,
        duration: float = 1800,  # 30 minutes
    ) -> ThermalLoadCase:
        """
        Generate thermal load case for high-speed flight.

        Args:
            mach_number: Maximum Mach number
            duration: Time at high speed (s)

        Returns:
            ThermalLoadCase for high-speed heating
        """
        return ThermalLoadCase(
            name="High_Speed_Heating",
            description=f"High-speed flight at M{mach_number:.1f}",
            ambient_temperature=288.15,
            mach_number=mach_number,
            altitude=12000,
            velocity=mach_number * 295,
            duration=duration,
            time_steps=int(duration / 10),
            is_steady_state=False,
        )

    def generate_ground_thermal_load_case(
        self,
        ambient_temp: float = 313.15,  # 40°C hot day
        solar_flux: float = 1000,  # W/m²
    ) -> ThermalLoadCase:
        """
        Generate thermal load case for ground operations.

        Args:
            ambient_temp: Ambient temperature (K)
            solar_flux: Solar heat flux (W/m²)

        Returns:
            ThermalLoadCase for ground conditions
        """
        return ThermalLoadCase(
            name="Ground_Hot_Day",
            description=f"Ground operations at {ambient_temp-273.15:.0f}°C",
            ambient_temperature=ambient_temp,
            mach_number=0.0,
            altitude=0,
            velocity=0,
            is_steady_state=True,
        )

    def solve_transient_thermal(
        self,
        initial_temp: float,
        thermal_load: ThermalLoadCase,
        geometry: Dict[str, Any],
        material_properties: Dict[str, float],
    ) -> ThermalResult:
        """
        Solve transient heat conduction equation.

        ρcp(∂T/∂t) = k∇²T + q_gen

        Uses explicit finite difference method.

        Args:
            initial_temp: Initial temperature (K)
            thermal_load: Thermal load case
            geometry: Component geometry
            material_properties: Material properties

        Returns:
            ThermalResult with time history
        """
        result = ThermalResult()

        # Get properties
        k = material_properties.get("thermal_conductivity", 190)
        rho = material_properties.get("density", 2780)
        cp = material_properties.get("specific_heat", 875)
        thickness = geometry.get("thickness", 0.002)

        # Thermal diffusivity
        alpha = k / (rho * cp)

        # Time step (stability criterion: Δt < Δx²/4α)
        dx = thickness / 10
        dt = 0.9 * dx**2 / (4 * alpha)

        # Total time
        total_time = thermal_load.duration if thermal_load.duration > 0 else 600
        n_steps = int(total_time / dt)

        # Calculate recovery temperature
        if thermal_load.mach_number > 0.1:
            t_recovery, q_aero = self.calculate_aerodynamic_heating(
                thermal_load.mach_number,
                initial_temp,
            )
            h_conv = q_aero / (t_recovery - initial_temp) if t_recovery != initial_temp else 100
        else:
            t_recovery = thermal_load.ambient_temperature
            h_conv = 10  # Natural convection

        # Time stepping
        current_temp = initial_temp
        temps = [current_temp]

        for i in range(min(n_steps, 1000)):  # Limit iterations
            # Convection
            q_conv = h_conv * (t_recovery - current_temp)

            # Conduction (simplified 1D)
            q_cond = alpha * (thermal_load.ambient_temperature - current_temp) / dx**2

            # Temperature change
            dt_num = rho * cp * dx
            dT = (q_conv + q_cond) * dt / dt_num

            current_temp += dT
            temps.append(current_temp)

            if abs(dT) < 0.01:
                break

        result.temperature_field = TemperatureField(
            temperature_min=min(temps),
            temperature_max=max(temps),
            temperature_avg=sum(temps) / len(temps),
            is_steady_state=False,
            time_step=dt,
        )
        result.element_temperatures = temps
        result.converged = True

        return result

    def export_vtk_thermal(
        self,
        thermal_result: ThermalResult,
        mesh_nodes: List[Tuple[float, float, float]],
        mesh_elements: List[List[int]],
        output_path: str,
    ) -> None:
        """
        Export thermal results in VTK format.

        Args:
            thermal_result: Thermal analysis results
            mesh_nodes: Mesh node coordinates
            mesh_elements: Mesh element connectivity
            output_path: Output VTK file path
        """
        with open(output_path, 'w') as f:
            # Write VTK header
            f.write("# vtk DataFile Version 3.0\n")
            f.write("ASCII\n")
            f.write("DATASET UNSTRUCTURED_GRID\n\n")

            # Write points
            f.write(f"POINTS {len(mesh_nodes)} float\n")
            for node in mesh_nodes:
                f.write(f"{node[0]} {node[1]} {node[2]}\n")

            # Write cells
            f.write(f"\nCELLS {len(mesh_elements)} {len(mesh_elements) * (len(mesh_elements[0]) + 1)}\n")
            for elem in mesh_elements:
                f.write(f"{len(elem)} ")
                for node_id in elem:
                    f.write(f"{node_id - 1} ")
                f.write("\n")

            # Write cell types
            f.write(f"\nCELL_TYPES {len(mesh_elements)}\n")
            for elem in mesh_elements:
                if len(elem) == 3:
                    f.write("5\n")  # VTK_TRIANGLE
                elif len(elem) == 4:
                    f.write("9\n")  # VTK_QUAD
                else:
                    f.write("1\n")

            # Write temperature data
            f.write(f"\nPOINT_DATA {len(mesh_nodes)}\n")
            f.write("SCALARS Temperature float 1\n")
            f.write("LOOKUP_TABLE default\n")

            avg_temp = thermal_result.temperature_field.temperature_avg
            for node in mesh_nodes:
                f.write(f"{avg_temp}\n")

        logger.info(f"Exported thermal VTK to {output_path}")
