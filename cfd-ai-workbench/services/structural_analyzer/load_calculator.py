"""
Load Calculator (Phase G.1)

Calculates structural load cases from aerodynamic analysis results.

Features:
1. Load case generation from CFD pressure distribution
2. Lift, drag, and moment calculations
3. Load factor analysis (maneuver and gust)
4. Inertial load calculation
5. Combined load case generation

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class LoadCaseType(Enum):
    """Types of structural load cases"""
    LIMIT = "limit"  # Limit load (maximum expected in service)
    ULTIMATE = "ultimate"  # Ultimate load (limit * safety factor)
    MANEUVER = "maneuver"  # Maneuver envelope
    GUST = "gust"  # Gust load
    LANDING = "landing"  # Landing impact
    PRESSURE = "pressure"  # Pressure differential
    THERMAL = "thermal"  # Thermal gradient


@dataclass
class AerodynamicLoads:
    """Aerodynamic loads from CFD analysis"""

    # Forces (N)
    lift: float
    drag: float
    side_force: float = 0.0

    # Moments (N·m)
    rolling_moment: float = 0.0
    pitching_moment: float = 0.0
    yawing_moment: float = 0.0

    # Pressure distribution (simplified)
    pressure_distribution: Dict[str, float] = field(default_factory=dict)

    # Flight conditions
    velocity: float = 0.0  # m/s
    altitude: float = 0.0  # m
    mach_number: float = 0.0
    angle_of_attack: float = 0.0  # degrees

    # Reference geometry
    reference_area: float = 0.0  # m²
    reference_chord: float = 0.0  # m
    reference_span: float = 0.0  # m


@dataclass
class LoadCase:
    """Structural load case definition"""

    name: str
    load_case_type: LoadCaseType

    # Loads
    point_loads: List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]] = field(default_factory=list)  # (position, force_vector)
    distributed_loads: Dict[str, Tuple[float, float, float]] = field(default_factory=dict)  # (face_name, pressure_vector)
    moments: List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]] = field(default_factory=list)  # (position, moment_vector)

    # Load factors
    load_factor_n: float = 1.0  # Normal load factor
    safety_factor: float = 1.5

    # Moments
    rolling_moment: float = 0.0
    pitching_moment: float = 0.0
    yawing_moment: float = 0.0

    # Inertial loads
    include_inertial: bool = False
    acceleration: Tuple[float, float, float] = (0, 0, 0)  # m/s²

    # Description
    description: str = ""


class LoadCalculator:
    """
    Calculates structural load cases from aerodynamic results.

    Key capabilities:
    1. Convert CFD pressure to structural loads
    2. Apply load factors for different flight conditions
    3. Calculate inertial loads
    4. Combine multiple load sources
    5. Generate critical load combinations
    """

    def __init__(self):
        self.load_cases: List[LoadCase] = []

        # Standard load factors
        self.limit_load_factor = 2.5  # Transport category
        self.ultimate_safety_factor = 1.5

    def calculate_aerodynamic_loads(
        self,
        pressure_field: Dict[str, float],
        velocity: float,
        rho: float = 1.225,
    ) -> AerodynamicLoads:
        """
        Calculate total aerodynamic loads from pressure field.

        Args:
            pressure_field: Dictionary mapping face IDs to pressure values
            velocity: Free stream velocity (m/s)
            rho: Air density (kg/m³)

        Returns:
            AerodynamicLoads object
        """
        # Calculate dynamic pressure
        q = 0.5 * rho * velocity**2

        # Integrate pressures (simplified - assumes face areas are known)
        total_lift = 0.0
        total_drag = 0.0

        for face_id, pressure in pressure_field.items():
            # Simplified: assume pressure contributes to lift/drag
            # In reality, would need to project by surface normal
            total_lift += abs(pressure)  # Simplified
            total_drag += abs(pressure) * 0.1  # Simplified drag contribution

        return AerodynamicLoads(
            lift=total_lift * q,
            drag=total_drag * q,
            velocity=velocity,
            mach_number=velocity / 343.0,  # Speed of sound at sea level
            pressure_distribution=pressure_field,
        )

    def generate_maneuver_load_cases(
        self,
        aero_loads: AerodynamicLoads,
        component_type: str = "wing",
    ) -> List[LoadCase]:
        """
        Generate maneuver load cases.

        Covers:
        - Positive maneuver (pull-up, n > 1)
        - Negative maneuver (push-down, n < 0)
        - Rolling maneuver
        - Pitching maneuver

        Args:
            aero_loads: Baseline aerodynamic loads
            component_type: Type of component (affects load application)

        Returns:
            List of LoadCase objects
        """
        load_cases = []

        # Positive maneuver (pull-up) - most critical for wing
        n_positive = self.limit_load_factor
        load_cases.append(LoadCase(
            name=f"Positive_Maneuver_n={n_positive}",
            load_case_type=LoadCaseType.MANEUVER,
            load_factor_n=n_positive,
            safety_factor=1.0,  # Applied at limit load level
            description=f"Pull-up maneuver at {n_positive}g",
        ))

        # Negative maneuver (push-down)
        n_negative = -1.0
        load_cases.append(LoadCase(
            name=f"Negative_Maneuver_n={n_negative}",
            load_case_type=LoadCaseType.MANEUVER,
            load_factor_n=n_negative,
            safety_factor=1.0,
            description=f"Push-down maneuver at {n_negative}g",
        ))

        # Rolling maneuver (asymmetric wing loading)
        load_cases.append(LoadCase(
            name="Rolling_Maneuver",
            load_case_type=LoadCaseType.MANEUVER,
            load_factor_n=1.0,
            rolling_moment=aero_loads.rolling_moment * 2.0,  # Amplified for maneuver
            description="Rolling maneuver with aileron deflection",
        ))

        # Pitching maneuver
        load_cases.append(LoadCase(
            name="Pitching_Maneuver",
            load_case_type=LoadCaseType.MANEUVER,
            load_factor_n=1.0,
            pitching_moment=aero_loads.pitching_moment * 2.0,
            description="Pitching maneuver with elevator deflection",
        ))

        return load_cases

    def generate_gust_load_cases(
        self,
        aero_loads: AerodynamicLoads,
        wing_span: float = 10.0,
        wing_area: float = 25.0,
    ) -> List[LoadCase]:
        """
        Generate gust load cases.

        Based on simplified gust load formula:
        ΔL = 0.5 * ρ * V * U * S * gust_gradient

        Args:
            aero_loads: Baseline aerodynamic loads
            wing_span: Wing span (m)
            wing_area: Wing area (m²)

        Returns:
            List of LoadCase objects
        """
        load_cases = []

        # Simplified gust calculation
        # U = gust velocity (m/s)
        # For transport category: U = 15.2 m/s at sea level, decreasing with altitude

        gust_velocities = [10.0, 15.2, 20.0]  # m/s

        for gust_u in gust_velocities:
            gust_load_factor = 1.0 + (gust_u * 2.0) / aero_loads.velocity

            load_case = LoadCase(
                name=f"Gust_U={gust_u:.1f}m/s",
                load_case_type=LoadCaseType.GUST,
                load_factor_n=gust_load_factor,
                safety_factor=1.0,
                description=f"Vertical gust at {gust_u:.1f} m/s",
            )

            load_cases.append(load_case)

        return load_cases

    def generate_landing_load_cases(
        self,
        aircraft_mass: float = 50000,  # kg
        descent_rate: float = 3.0,  # m/s
        wing_span: float = 10.0,
    ) -> List[LoadCase]:
        """
        Generate landing load cases.

        Includes:
        - Level landing
        - Tail-down landing
        - One-wheel landing

        Args:
            aircraft_mass: Aircraft mass (kg)
            descent_rate: Vertical descent rate (m/s)
            wing_span: Wing span (m)

        Returns:
            List of LoadCase objects
        """
        load_cases = []

        # Calculate landing impact load factor
        # Simplified: n = 1 + (V²) / (2 * g * δ)
        g = 9.81
        stroke = 0.5  # Landing gear stroke (m)

        impact_load_factor = 1.0 + (descent_rate**2) / (2 * g * stroke)
        impact_load_factor = min(impact_load_factor, 3.0)  # Cap at 3g

        # Level landing
        load_cases.append(LoadCase(
            name="Level_Landing",
            load_case_type=LoadCaseType.LANDING,
            load_factor_n=impact_load_factor,
            safety_factor=1.0,
            description=f"Level landing at {descent_rate} m/s descent",
        ))

        # Tail-down landing (higher load on main gear)
        load_cases.append(LoadCase(
            name="Tail_Down_Landing",
            load_case_type=LoadCaseType.LANDING,
            load_factor_n=impact_load_factor * 1.2,  # Increased due to tail-down
            safety_factor=1.0,
            description="Tail-down landing (higher main gear load)",
        ))

        return load_cases

    def apply_load_factor(
        self,
        base_loads: AerodynamicLoads,
        load_factor: float,
    ) -> AerodynamicLoads:
        """
        Apply load factor to baseline aerodynamic loads.

        Args:
            base_loads: Baseline loads (1g flight)
            load_factor: Load factor n

        Returns:
            Scaled AerodynamicLoads
        """
        return AerodynamicLoads(
            lift=base_loads.lift * load_factor,
            drag=base_loads.drag * load_factor,
            side_force=base_loads.side_force * load_factor,
            rolling_moment=base_loads.rolling_moment * load_factor,
            pitching_moment=base_loads.pitching_moment * load_factor,
            yawing_moment=base_loads.yawing_moment * load_factor,
            velocity=base_loads.velocity,
            altitude=base_loads.altitude,
            mach_number=base_loads.mach_number,
            angle_of_attack=base_loads.angle_of_attack,
            reference_area=base_loads.reference_area,
            reference_chord=base_loads.reference_chord,
            reference_span=base_loads.reference_span,
        )

    def generate_ultimate_load_case(
        self,
        limit_load_case: LoadCase,
    ) -> LoadCase:
        """
        Generate ultimate load case from limit load case.

        Ultimate = Limit × Safety Factor

        Args:
            limit_load_case: Limit load case

        Returns:
            Ultimate load case
        """
        ultimate_load = limit_load_case

        # Scale loads by safety factor
        ultimate_load.load_factor_n *= self.ultimate_safety_factor
        ultimate_load.name = f"{limit_load_case.name}_Ultimate"
        ultimate_load.load_case_type = LoadCaseType.ULTIMATE
        ultimate_load.description = f"{limit_load_case.description} (Ultimate)"

        return ultimate_load

    def calculate_shear_force(
        self,
        aero_loads: AerodynamicLoads,
        span_location: float,  # Normalized position along span (0-1)
    ) -> float:
        """
        Calculate shear force at a given span location.

        Simplified elliptical lift distribution.

        Args:
            aero_loads: Aerodynamic loads
            span_location: Position along wing span (0=root, 1=tip)

        Returns:
            Shear force (N)
        """
        # Elliptical lift distribution
        # Lift per unit span = L_total * (4 / π * span) * sqrt(1 - (2y/span)²)

        total_lift = aero_loads.lift
        span = aero_loads.reference_span

        if span == 0:
            return 0.0

        # Calculate cumulative shear
        # Simplified: V = ∫ (lift/span) dy from y to tip
        # For elliptical: V(y) = L_total * (1/2 - (2y)/(π*span))

        y = span_location * span / 2  # Convert to absolute position

        shear = total_lift * 0.5 * (1 - span_location)

        return max(0, shear)

    def calculate_bending_moment(
        self,
        aero_loads: AerodynamicLoads,
        span_location: float,
    ) -> float:
        """
        Calculate bending moment at a given span location.

        Simplified for elliptical lift distribution.

        Args:
            aero_loads: Aerodynamic loads
            span_location: Position along wing span (0=root, 1=tip)

        Returns:
            Bending moment (N·m)
        """
        total_lift = aero_loads.lift
        span = aero_loads.reference_span
        chord = aero_loads.reference_chord

        if span == 0 or chord == 0:
            return 0.0

        # Simplified: Maximum moment at root for uniform load
        # M_max = L * span / 8 (for uniform load)
        # For elliptical: M_max ≈ L * span / 10

        max_moment = total_lift * span / 10.0

        # Moment decreases towards tip
        moment = max_moment * (1 - span_location)

        return max(0, moment)

    def get_critical_load_cases(
        self,
        aero_loads: AerodynamicLoads,
    ) -> List[LoadCase]:
        """
        Get the most critical load cases for design.

        Returns the load cases that typically govern structural design.

        Args:
            aero_loads: Baseline aerodynamic loads

        Returns:
            List of critical LoadCase objects
        """
        critical_cases = []

        # 1. Positive maneuver (often governs wing upper surface)
        maneuver_cases = self.generate_maneuver_load_cases(aero_loads)
        for case in maneuver_cases:
            if case.load_factor_n > 1.0:
                critical_cases.append(case)

        # 2. Gust loads (can govern for certain configurations)
        gust_cases = self.generate_gust_load_cases(aero_loads)
        critical_cases.extend(gust_cases[:2])  # Take highest 2

        # 3. Landing (can govern for landing gear and support structure)
        landing_cases = self.generate_landing_load_cases()
        critical_cases.append(landing_cases[0])

        return critical_cases

    def export_openfoam_boundary_conditions(
        self,
        load_case: LoadCase,
        output_path: str,
    ) -> None:
        """
        Export load case as OpenFOAM boundary conditions for FSI analysis.

        Creates files compatible with OpenFOAM's solidDisplacementFoam solver.

        Args:
            load_case: Load case to export
            output_path: Output directory path
        """
        from pathlib import Path

        output = Path(output_path)
        output.mkdir(parents=True, exist_ok=True)

        # Create 0/displacement file (for solid mechanics)
        disp_file = output / "0" / "displacement"
        disp_file.parent.mkdir(parents=True, exist_ok=True)

        with open(disp_file, 'w') as f:
            # Write header
            f.write("FoamFile\n")
            f.write("{\n")
            f.write("    version     2.0;\n")
            f.write("    format      ascii;\n")
            f.write("    class       volVectorField;\n")
            f.write("    location    \"0\";\n")
            f.write("}\n")
            f.write("// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //\n")
            f.write("\ndimensions      [0 3 -1];\n\n")
            f.write("internalField   uniform (0 0 0);\n\n")
            f.write("boundaryField\n")
            f.write("{\n")

            # Fixed boundary condition (root)
            f.write('    "wing_root"\n')
            f.write("    {\n")
            f.write("        type            fixedValue;\n")
            f.write("        value           uniform (0 0 0);\n")
            f.write("    }\n")
            f.write("\n")

            # Load boundary condition (pressure)
            if load_case.distributed_loads:
                for face_name, pressure in load_case.distributed_loads.items():
                    f.write(f'    "{face_name}"\n')
                    f.write("    {\n")
                    f.write("        type            tractionDisplacement;\n")
                    f.write(f"        traction        uniform ({pressure[0]} {pressure[1]} {pressure[2]});\n")
                    f.write("    }\n")
                    f.write("\n")

            f.write("}\n")

        logger.info(f"Exported load case to {disp_file}")
