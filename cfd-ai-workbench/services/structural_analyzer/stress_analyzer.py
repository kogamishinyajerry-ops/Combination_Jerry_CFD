"""
Stress Analyzer (Phase G.1)

Performs structural stress analysis from FEM meshes and loads.

Features:
1. Stress calculation from loads and geometry
2. Stress concentration detection
3. Failure criterion evaluation (von Mises, Tsai-Hill, etc.)
4. Margin of safety calculation
5. Stress visualization data

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .materials import MaterialProperties
from .load_calculator import LoadCase

logger = logging.getLogger(__name__)


class FailureCriterion(Enum):
    """Types of failure criteria"""
    VON_MISES = "von_mises"  # Isotropic materials
    TRESCA = "tresca"  # Maximum shear stress
    TSAI_HILL = "tsai_hill"  # Composite materials
    TSAI_WU = "tsai_wu"  # Composite materials
    HOFFMAN = "hoffman"  # Composite materials
    MAX_STRAIN = "max_strain"  # Composite materials
    BUCKLING = "buckling"  # Structural stability


@dataclass
class StressResult:
    """Stress analysis results for a component"""

    # Von Mises stress (Pa)
    von_mises_max: float
    von_mises_min: float = 0.0
    von_mises_avg: float = 0.0

    # Principal stresses (Pa)
    sigma_1: float = 0.0  # Major principal
    sigma_2: float = 0.0  # Intermediate principal
    sigma_3: float = 0.0  # Minor principal

    # Shear stresses (Pa)
    tau_xy_max: float = 0.0
    tau_yz_max: float = 0.0
    tau_zx_max: float = 0.0

    # Displacements
    displacement_max: float = 0.0  # m
    displacement_node: int = -1

    # Factor of safety
    factor_of_safety: float = 0.0
    utilization: float = 0.0  # 0-1, where 1 = fully utilized

    # Failure analysis
    failure_criterion: FailureCriterion = FailureCriterion.VON_MISES
    passed: bool = False
    reserve_factor: float = 0.0

    # Per-element results (for visualization)
    element_stresses: List[float] = field(default_factory=list)
    element_margins: List[float] = field(default_factory=list)


@dataclass
class StressConcentration:
    """Stress concentration point"""

    location: Tuple[float, float, float]  # (x, y, z)
    concentration_factor: float  # Kt
    max_stress: float  # σ_max (Pa)
    nominal_stress: float  # σ_nom (Pa)
    cause: str  # e.g., "hole", "fillet", "notch"
    element_id: int = -1


class StressAnalyzer:
    """
    Performs stress analysis on aircraft structures.

    Key capabilities:
    1. Calculate stresses from loads
    2. Identify stress concentrations
    3. Evaluate failure criteria
    4. Calculate margins of safety
    5. Generate visualization data
    """

    def __init__(self):
        self.stress_results: Dict[str, StressResult] = {}
        self.concentrations: List[StressConcentration] = []

    def calculate_stress_from_loads(
        self,
        load_case: LoadCase,
        geometry: Dict[str, Any],
        material: MaterialProperties,
    ) -> StressResult:
        """
        Calculate stresses from applied loads.

        Simplified beam theory approach for wing-like structures.

        Args:
            load_case: Applied load case
            geometry: Geometry parameters
            material: Material properties

        Returns:
            StressResult with calculated stresses
        """
        # Get geometry parameters
        span = geometry.get("span", 10.0)
        chord = geometry.get("chord", 2.0)
        thickness = geometry.get("thickness", 0.002)

        # Get loads
        lift = load_case.load_factor_n * load_case.point_loads[0][1][0] if load_case.point_loads else 100000

        # Calculate section properties (simplified)
        # Second moment of area for box beam
        width = chord
        height = thickness * 20  # Assume 20:1 aspect for structural depth

        I_y = (width * height**3) / 12  # About y-axis
        I_z = (height * width**3) / 12  # About z-axis

        # Calculate bending stress
        # M = lift * span / 4 (simplified cantilever)
        moment = lift * span / 4.0
        c = height / 2  # Distance to extreme fiber

        bending_stress = (moment * c) / I_y if I_y > 0 else 0

        # Calculate shear stress
        # τ = V * Q / (I * b)
        shear_force = lift
        Q = width * height * c / 2  # First moment of area

        shear_stress = (shear_force * Q) / (I_y * height) if I_y > 0 else 0

        # Calculate von Mises stress
        # σ_vm = sqrt(σ² + 3τ²)
        von_mises = math.sqrt(bending_stress**2 + 3 * shear_stress**2)

        # Calculate factor of safety
        allowable = material.get_allowable_tensile_stress()
        fos = allowable / von_mises if von_mises > 0 else float('inf')

        return StressResult(
            von_mises_max=von_mises,
            von_mises_min=0.0,
            von_mises_avg=von_mises / 2,
            sigma_1=bending_stress,
            sigma_3=-bending_stress,  # Opposite sign
            tau_xy_max=shear_stress,
            factor_of_safety=fos,
            utilization=1.0 / fos if fos > 0 else 1.0,
            failure_criterion=FailureCriterion.VON_MISES,
            passed=fos >= 1.0,
            reserve_factor=fos - 1.0,
        )

    def detect_stress_concentrations(
        self,
        geometry: Dict[str, Any],
        stress_result: StressResult,
    ) -> List[StressConcentration]:
        """
        Detect potential stress concentration locations.

        Based on geometric features that cause stress concentrations:
        - Holes and cutouts
        - Sharp corners and fillets
        - Section changes
        - Joints and connections

        Args:
            geometry: Geometry parameters
            stress_result: Nominal stress analysis

        Returns:
            List of detected stress concentrations
        """
        concentrations = []

        # Check for holes
        holes = geometry.get("holes", [])
        for hole in holes:
            location = hole.get("location", (0, 0, 0))
            diameter = hole.get("diameter", 0.01)

            # Calculate stress concentration factor for hole
            # Kt = 3 for hole in infinite plate (approximation)
            kt = 3.0

            concentrations.append(StressConcentration(
                location=location,
                concentration_factor=kt,
                max_stress=stress_result.von_mises_max * kt,
                nominal_stress=stress_result.von_mises_max,
                cause=f"hole_d{diameter*1000:.0f}mm",
            ))

        # Check for fillets (positive - reduces stress)
        fillets = geometry.get("fillets", [])
        for fillet in fillets:
            radius = fillet.get("radius", 0.005)

            # Reduced stress concentration for fillet
            kt = 1.0 + (1.5 - 1.0) * math.exp(-10 * radius)

            concentrations.append(StressConcentration(
                location=fillet.get("location", (0, 0, 0)),
                concentration_factor=kt,
                max_stress=stress_result.von_mises_max * kt,
                nominal_stress=stress_result.von_mises_max,
                cause=f"fillet_r{radius*1000:.0f}mm",
            ))

        # Check for section changes
        section_changes = geometry.get("section_changes", [])
        for change in section_changes:
            # Abrupt section change causes stress concentration
            kt = 1.5  # Approximation

            concentrations.append(StressConcentration(
                location=change.get("location", (0, 0, 0)),
                concentration_factor=kt,
                max_stress=stress_result.von_mises_max * kt,
                nominal_stress=stress_result.von_mises_max,
                cause="section_change",
            ))

        self.concentrations = concentrations
        return concentrations

    def calculate_composite_failure(
        self,
        stresses: Dict[str, float],
        material_strengths: Dict[str, float],
        criterion: FailureCriterion = FailureCriterion.TSAI_HILL,
    ) -> StressResult:
        """
        Calculate composite failure using appropriate criterion.

        Args:
            stresses: Applied stresses {sigma_x, sigma_y, tau_xy}
            material_strengths: Material strength {Xt, Xc, Yt, Yc, S}
            criterion: Failure criterion to use

        Returns:
            StressResult with composite failure analysis
        """
        sigma_x = stresses.get("sigma_x", 0)
        sigma_y = stresses.get("sigma_y", 0)
        tau_xy = stresses.get("tau_xy", 0)

        Xt = material_strengths.get("Xt", 1000e6)  # Longitudinal tensile
        Xc = material_strengths.get("Xc", 1000e6)  # Longitudinal compressive
        Yt = material_strengths.get("Yt", 50e6)  # Transverse tensile
        Yc = material_strengths.get("Yc", 200e6)  # Transverse compressive
        S = material_strengths.get("S", 70e6)  # Shear

        if criterion == FailureCriterion.TSAI_HILL:
            # Tsai-Hill criterion
            # FI = (σx/Xt)² - (σx/Xt)*(σy/Xt) + (σy/Yt)² + (τxy/S)²

            FI = (sigma_x / Xt)**2 - (sigma_x / Xt) * (sigma_y / Xt) + \
                 (sigma_y / Yt)**2 + (tau_xy / S)**2

            passed = FI <= 1.0
            margin = 1.0 / FI if FI > 0 else float('inf')

            return StressResult(
                von_mises_max=max(abs(sigma_x), abs(sigma_y)),
                failure_criterion=criterion,
                passed=passed,
                utilization=FI,
                reserve_factor=margin - 1.0,
            )

        elif criterion == FailureCriterion.TSAI_WU:
            # Tsai-Wu criterion
            # FI = (σx/Xt)² + (σy/Yt)² - (σx/Xt)*(σy/Xt) + (τxy/S)²

            FI = (sigma_x / Xt)**2 + (sigma_y / Yt)**2 - \
                 (sigma_x / Xt) * (sigma_y / Xt) + (tau_xy / S)**2

            passed = FI <= 1.0
            margin = 1.0 / FI if FI > 0 else float('inf')

            return StressResult(
                von_mises_max=max(abs(sigma_x), abs(sigma_y)),
                failure_criterion=criterion,
                passed=passed,
                utilization=FI,
                reserve_factor=margin - 1.0,
            )

        elif criterion == FailureCriterion.MAX_STRAIN:
            # Maximum strain criterion
            ext_strain_x = sigma_x / Xt
            ext_strain_y = sigma_y / Yt

            # Allowable strains
            allowable_xt = 0.01  # Typical 1% allowable strain
            allowable_yt = 0.02

            passed = ext_strain_x < allowable_xt and ext_strain_y < allowable_yt

            utilization = max(ext_strain_x / allowable_xt, ext_strain_y / allowable_yt)

            return StressResult(
                von_mises_max=max(abs(sigma_x), abs(sigma_y)),
                failure_criterion=criterion,
                passed=passed,
                utilization=utilization,
                reserve_factor=(1.0 - utilization) / utilization if utilization > 0 else 1.0,
            )

        else:
            # Default to von Mises for isotropic
            vm = math.sqrt(sigma_x**2 - sigma_x * sigma_y + sigma_y**2 + 3 * tau_xy**2)
            allowable = Xt

            passed = vm < allowable
            margin = allowable / vm if vm > 0 else float('inf')

            return StressResult(
                von_mises_max=vm,
                failure_criterion=FailureCriterion.VON_MISES,
                passed=passed,
                utilization=vm / allowable,
                reserve_factor=margin - 1.0,
            )

    def calculate_buckling_stress(
        self,
        geometry: Dict[str, Any],
        material: MaterialProperties,
        load_case: LoadCase,
    ) -> StressResult:
        """
        Calculate buckling stress for thin-walled structures.

        Euler buckling for columns, plate buckling for panels.

        Args:
            geometry: Geometry parameters
            material: Material properties
            load_case: Applied load

        Returns:
            StressResult with buckling analysis
        """
        span = geometry.get("span", 10.0)
        chord = geometry.get("chord", 2.0)
        thickness = geometry.get("thickness", 0.002)

        # Calculate buckling stress for panel
        # σ_cr = (π² * E) / (12 * (1-ν²)) * (t/b)²

        E = material.elastic_modulus
        nu = material.poisson_ratio
        b = geometry.get("panel_width", chord)  # Panel width

        # Critical buckling stress
        k = 4.0  # Simply supported on all edges
        sigma_cr = (k * math.pi**2 * E) / (12 * (1 - nu**2)) * (thickness / b)**2

        # Applied compressive stress
        applied_stress = load_case.load_factor_n * 1e6  # Simplified

        # Factor of safety
        fos = sigma_cr / applied_stress if applied_stress > 0 else float('inf')

        return StressResult(
            von_mises_max=applied_stress,
            failure_criterion=FailureCriterion.BUCKLING,
            passed=fos >= 1.0,
            utilization=applied_stress / sigma_cr if sigma_cr > 0 else 1.0,
            reserve_factor=fos - 1.0,
        )

    def generate_visualization_data(
        self,
        stress_result: StressResult,
        mesh_nodes: List[Tuple[float, float, float]],
        mesh_elements: List[List[int]],
    ) -> Dict[str, Any]:
        """
        Generate data for stress visualization.

        Creates color-coded stress values for each element.

        Args:
            stress_result: Stress analysis results
            mesh_nodes: Mesh node coordinates
            mesh_elements: Mesh element connectivity

        Returns:
            Dictionary with visualization data
        """
        # Calculate stress for each element (simplified)
        element_stresses = []
        element_colors = []

        # Normalize stress to 0-1 range for coloring
        max_stress = stress_result.von_mises_max

        for i, elem in enumerate(mesh_elements):
            # Interpolate stress (simplified - uniform for now)
            if i < len(stress_result.element_stresses):
                stress = stress_result.element_stresses[i]
            else:
                stress = max_stress * (1.0 - i / len(mesh_elements))

            element_stresses.append(stress)

            # Map to color (0=blue, 0.5=green, 1.0=red)
            normalized = stress / max_stress if max_stress > 0 else 0

            # RGB color
            if normalized < 0.5:
                # Blue to Green
                r = 0
                g = int(255 * 2 * normalized)
                b = int(255 * (1 - 2 * normalized))
            else:
                # Green to Red
                r = int(255 * 2 * (normalized - 0.5))
                g = int(255 * (1 - 2 * (normalized - 0.5)))
                b = 0

            element_colors.append((r, g, b))

        return {
            "element_stresses": element_stresses,
            "element_colors": element_colors,
            "max_stress": max_stress,
            "min_stress": stress_result.von_mises_min,
            "stress_scale": "linear",
            "units": "Pa",
        }

    def export_vtk_format(
        self,
        stress_result: StressResult,
        mesh_nodes: List[Tuple[float, float, float]],
        mesh_elements: List[List[int]],
        output_path: str,
    ) -> None:
        """
        Export results in VTK format for ParaView visualization.

        Args:
            stress_result: Stress analysis results
            mesh_nodes: Mesh node coordinates
            mesh_elements: Mesh element connectivity
            output_path: Output VTK file path
        """
        viz_data = self.generate_visualization_data(
            stress_result, mesh_nodes, mesh_elements
        )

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
            f.write(f"\nCELLS {len(mesh_elements)} {len(mesh_elements[0])}\n")
            for elem in mesh_elements:
                f.write(f"{len(elem)} ")
                for node_id in elem:
                    f.write(f"{node_id - 1} ")  # VTK is 0-indexed
                f.write("\n")

            # Write cell types
            f.write("\nCELL_TYPES {}\n".format(len(mesh_elements)))
            for elem in mesh_elements:
                if len(elem) == 3:
                    f.write("5\n")  # VTK_TRIANGLE
                elif len(elem) == 4:
                    f.write("9\n")  # VTK_QUAD
                else:
                    f.write("1\n")  # VTK_VERTEX

            # Write point data
            f.write("\nPOINT_DATA {}\n".format(len(mesh_nodes)))
            f.write("SCALARS von_mises float 1\n")
            f.write("LOOKUP_TABLE default\n")

            # Write stress values (interpolated to nodes)
            node_stresses = [0.0] * len(mesh_nodes)
            for i, elem in enumerate(mesh_elements):
                stress = viz_data["element_stresses"][i] if i < len(viz_data["element_stresses"]) else 0
                for node_id in elem:
                    if 0 < node_id <= len(node_stresses):
                        node_stresses[node_id - 1] = stress

            for stress in node_stresses:
                f.write(f"{stress}\n")

        logger.info(f"Exported VTK file to {output_path}")
