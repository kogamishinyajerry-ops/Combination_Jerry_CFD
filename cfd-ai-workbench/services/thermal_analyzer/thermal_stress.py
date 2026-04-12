"""
Thermal Stress Calculator (Phase G.2)

Calculates thermal stresses from temperature fields.

Features:
1. Thermal strain calculation
2. Thermal stress in constrained structures
3. CTE mismatch analysis
4. Thermal-mechanical coupling
5. Fatigue life under thermal cycling

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .thermal_analyzer import TemperatureField, ThermalResult

logger = logging.getLogger(__name__)


@dataclass
class ThermalStressResult:
    """Results of thermal stress analysis"""

    # Stresses (Pa)
    thermal_stress_max: float = 0.0
    thermal_stress_min: float = 0.0
    thermal_stress_avg: float = 0.0

    # Strains
    thermal_strain_max: float = 0.0
    thermal_strain_avg: float = 0.0

    # Displacements
    thermal_displacement_max: float = 0.0  # m
    displacement_location: Tuple[float, float, float] = (0, 0, 0)

    # Failure analysis
    exceeded_allowable: bool = False
    stress_concentration_factor: float = 1.0

    # Per-element results
    element_thermal_stresses: List[float] = field(default_factory=list)
    element_thermal_strains: List[float] = field(default_factory=list)


@dataclass
class ThermalCycleResult:
    """Results of thermal cycle fatigue analysis"""

    cycles_to_failure: float = 0.0
    damage_per_cycle: float = 0.0
    accumulated_damage: float = 0.0

    # Cycle parameters
    temp_min: float = 0.0
    temp_max: float = 0.0
    temp_range: float = 0.0

    # Stress range
    stress_range: float = 0.0

    # Assessment
    passed: bool = False
    safety_factor: float = 0.0


class ThermalStressCalculator:
    """
    Calculates thermal stresses from temperature fields.

    Key capabilities:
    1. Compute thermal strain from temperature change
    2. Calculate thermal stress in constrained structures
    3. Analyze CTE mismatch in multi-material joints
    4. Evaluate thermal fatigue life
    5. Couple with mechanical loads
    """

    def __init__(self):
        self.results: Dict[str, ThermalStressResult] = {}

    def calculate_thermal_strain(
        self,
        temperature_change: float,
        cte: float,
    ) -> float:
        """
        Calculate thermal strain.

        ε_th = α * ΔT

        Args:
            temperature_change: Temperature change (K or °C)
            cte: Coefficient of thermal expansion (1/K)

        Returns:
            Thermal strain (dimensionless)
        """
        return cte * temperature_change

    def calculate_thermal_stress(
        self,
        temperature_field: TemperatureField,
        material_properties: Dict[str, float],
        geometry: Dict[str, Any],
        constraint_type: str = "fixed",
    ) -> ThermalStressResult:
        """
        Calculate thermal stress from temperature field.

        For fully constrained structure:
        σ_th = E * α * ΔT / (1 - ν)

        Args:
            temperature_field: Temperature distribution
            material_properties: Material properties
            geometry: Component geometry
            constraint_type: Type of constraint ("fixed", "free", "partial")

        Returns:
            ThermalStressResult
        """
        result = ThermalStressResult()

        # Get material properties
        E = material_properties.get("elastic_modulus", 73.1e9)  # Pa
        nu = material_properties.get("poisson_ratio", 0.33)
        alpha = material_properties.get("thermal_expansion", 23.2e-6)  # 1/K

        # Reference temperature (stress-free temperature)
        t_ref = material_properties.get("reference_temperature", 293.15)  # K

        # Temperature range
        t_max = temperature_field.temperature_max
        t_min = temperature_field.temperature_min
        t_avg = temperature_field.temperature_avg

        # Temperature changes
        dt_max = t_max - t_ref
        dt_min = t_min - t_ref
        dt_avg = t_avg - t_ref

        # Calculate thermal strains
        strain_max = self.calculate_thermal_strain(dt_max, alpha)
        strain_avg = self.calculate_thermal_strain(dt_avg, alpha)

        result.thermal_strain_max = strain_max
        result.thermal_strain_avg = strain_avg

        # Calculate thermal stresses based on constraint
        if constraint_type == "fixed":
            # Fully constrained
            factor = E / (1 - nu)
            result.thermal_stress_max = factor * strain_max
            result.thermal_stress_avg = factor * strain_avg

        elif constraint_type == "partial":
            # Partially constrained (50%)
            factor = 0.5 * E / (1 - nu)
            result.thermal_stress_max = factor * strain_max
            result.thermal_stress_avg = factor * strain_avg

        else:  # free
            # No thermal stress if free to expand
            result.thermal_stress_max = 0.0
            result.thermal_stress_avg = 0.0

        result.thermal_stress_min = result.thermal_stress_max * 0.8

        # Calculate thermal displacement for free expansion
        characteristic_length = geometry.get("characteristic_length", 1.0)
        result.thermal_displacement_max = strain_avg * characteristic_length

        # Check against allowable
        allowable_thermal = material_properties.get("allowable_thermal_stress", E * 0.002)
        result.exceeded_allowable = abs(result.thermal_stress_max) > allowable_thermal

        return result

    def calculate_cte_mismatch_stress(
        self,
        temperature_change: float,
        material1_props: Dict[str, float],
        material2_props: Dict[str, float],
        joint_geometry: Dict[str, float],
    ) -> ThermalStressResult:
        """
        Calculate stress from CTE mismatch at material interface.

        For bi-material strip:
        σ = E * (α1 - α2) * ΔT / (1 + (E1*t1²)/(E2*t2²))

        Args:
            temperature_change: Temperature change (K)
            material1_props: First material properties
            material2_props: Second material properties
            joint_geometry: Joint geometry (thicknesses, etc.)

        Returns:
            ThermalStressResult for mismatch stress
        """
        result = ThermalStressResult()

        # Get properties
        E1 = material1_props.get("elastic_modulus", 73.1e9)
        alpha1 = material1_props.get("thermal_expansion", 23.2e-6)
        t1 = joint_geometry.get("thickness1", 0.002)

        E2 = material2_props.get("elastic_modulus", 200e9)
        alpha2 = material2_props.get("thermal_expansion", 11.5e-6)
        t2 = joint_geometry.get("thickness2", 0.002)

        # CTE mismatch
        delta_alpha = alpha1 - alpha2

        # Calculate stress (simplified bi-material beam theory)
        # Assume plane strain condition
        denominator = 1 + (E1 * t1**3) / (E2 * t2**3)
        stress = E1 * delta_alpha * temperature_change / denominator

        result.thermal_stress_max = abs(stress)
        result.thermal_stress_avg = result.thermal_stress_max * 0.7

        # Corresponding strain
        result.thermal_strain_max = abs(delta_alpha * temperature_change)

        # Stress concentration at interface
        result.stress_concentration_factor = 2.0  # Typical for bi-material joints

        return result

    def analyze_thermal_cycling(
        self,
        temp_min: float,
        temp_max: float,
        material_properties: Dict[str, float],
        cycles_target: float = 10000,
    ) -> ThermalCycleResult:
        """
        Analyze fatigue life under thermal cycling.

        Uses Coffin-Manson type relation for thermal fatigue:
        Nf = C * (ΔT)^(-m)

        Args:
            temp_min: Minimum temperature (K)
            temp_max: Maximum temperature (K)
            material_properties: Material properties
            cycles_target: Target number of cycles

        Returns:
            ThermalCycleResult
        """
        result = ThermalCycleResult()

        result.temp_min = temp_min
        result.temp_max = temp_max
        result.temp_range = temp_max - temp_min

        # Get material properties
        E = material_properties.get("elastic_modulus", 73.1e9)
        alpha = material_properties.get("thermal_expansion", 23.2e-6)
        yield_strength = material_properties.get("yield_strength", 345e6)

        # Calculate thermal strain range
        strain_range = alpha * result.temp_range

        # Calculate stress range (assuming elastic)
        result.stress_range = E * strain_range

        # Coffin-Manson parameters (simplified)
        # Nf = A * (Δε)^(-b)
        A = 0.5  # Ductility coefficient
        b = 0.5  # Fatigue exponent

        # Calculate cycles to failure
        if strain_range > 0:
            result.cycles_to_failure = A / (strain_range ** b) * 1000
        else:
            result.cycles_to_failure = float('inf')

        # Damage per cycle (Miner's rule)
        result.damage_per_cycle = 1.0 / result.cycles_to_failure if result.cycles_to_failure > 0 else 0

        # Accumulated damage for target cycles
        result.accumulated_damage = result.damage_per_cycle * cycles_target

        # Safety factor
        result.safety_factor = result.cycles_to_failure / cycles_target if cycles_target > 0 else 0
        result.passed = result.safety_factor >= 1.0

        return result

    def combine_thermal_and_mechanical_stress(
        self,
        thermal_stress: float,
        mechanical_stress: float,
        sign_factor: float = 1.0,
    ) -> float:
        """
        Combine thermal and mechanical stresses.

        Args:
            thermal_stress: Thermal stress (Pa)
            mechanical_stress: Mechanical stress (Pa)
            sign_factor: +1 for additive, -1 for opposing

        Returns:
            Combined stress (Pa)
        """
        return thermal_stress + sign_factor * mechanical_stress

    def calculate_thermal_buckling_temperature(
        self,
        geometry: Dict[str, float],
        material_properties: Dict[str, float],
    ) -> float:
        """
        Calculate temperature rise that causes thermal buckling.

        For simply supported plate:
        ΔT_cr = (π² * t²) / (12 * α * L²)

        Args:
            geometry: Plate geometry
            material_properties: Material properties

        Returns:
            Critical temperature rise (K)
        """
        # Get properties
        alpha = material_properties.get("thermal_expansion", 23.2e-6)
        thickness = geometry.get("thickness", 0.002)
        length = geometry.get("length", 1.0)

        # Critical temperature for buckling
        dt_cr = (math.pi**2 * thickness**2) / (12 * alpha * length**2)

        return dt_cr

    def export_thermal_stress_vtk(
        self,
        thermal_result: ThermalStressResult,
        mesh_nodes: List[Tuple[float, float, float]],
        mesh_elements: List[List[int]],
        output_path: str,
    ) -> None:
        """
        Export thermal stress results in VTK format.

        Args:
            thermal_result: Thermal stress results
            mesh_nodes: Mesh node coordinates
            mesh_elements: Mesh element connectivity
            output_path: Output file path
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
            n_cells = len(mesh_elements)
            f.write(f"\nCELLS {n_cells} {n_cells * (len(mesh_elements[0]) + 1)}\n")
            for elem in mesh_elements:
                f.write(f"{len(elem)} ")
                for node_id in elem:
                    f.write(f"{node_id - 1} ")
                f.write("\n")

            # Write cell types
            f.write(f"\nCELL_TYPES {n_cells}\n")
            for _ in mesh_elements:
                f.write("9\n")  # VTK_QUAD

            # Write stress data
            f.write(f"\nCELL_DATA {n_cells}\n")
            f.write("SCALARS ThermalStress float 1\n")
            f.write("LOOKUP_TABLE default\n")

            for stress in thermal_result.element_thermal_stresses:
                f.write(f"{stress}\n")

        logger.info(f"Exported thermal stress VTK to {output_path}")
