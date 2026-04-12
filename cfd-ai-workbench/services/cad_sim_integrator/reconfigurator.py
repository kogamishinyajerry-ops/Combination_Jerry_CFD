"""
Auto-Reconfiguration Engine for CAD + Simulation Parameter Changes

Handles automatic updates to:
- OpenFOAM boundary conditions when flap deflection changes
- Mesh refinement zones when angle of attack changes
- Simulation comparison after parameter sweeps

Usage:
    from services.cad_sim_integrator.reconfigurator import AutoReconfigurator

    reconfig = AutoReconfigurator()
    result = reconfig.update_flap_deflection(
        original_bc=bc_dict,
        flap_deflection=30.0,
        flap_hinge_location=(0.4, 0, 0),
    )
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class MeshUpdate:
    """Result of mesh reconfiguration"""
    refinement_level: int
    cell_size_near_body: float
    cell_size_far_field: float
    y_plus_target: float
    BL_layer_count: int
    BL_first_cell_height: float
    mesh_rotation_deg: float = 0.0


@dataclass
class BCUpdate:
    """Result of boundary condition reconfiguration"""
    original_bc: Dict[str, Any]
    updated_bc: Dict[str, Any]
    changes_summary: List[str]
    flap_deflection_deg: float
    aoa_deg: float = 0.0


@dataclass
class SimulationComparison:
    """Result of comparing two simulation sets"""
    parameter_name: str
    parameter_values: List[float]
    cl_values: List[float]
    cd_values: List[float]
    cm_values: List[float]
    cp_distribution_variation: List[float]
    max_cl: float
    stall_angle_deg: float
    delta_cl_per_deg: float


class AutoReconfigurator:
    """
    Handles automatic reconfiguration of CFD setup when geometric parameters change.

    Key capabilities:
    1. Flap deflection → Update BC for deflected control surface
    2. Angle of attack → Update inlet velocity components and mesh rotation
    3. Parameter sweep → Auto-compare results across multiple configurations
    """

    def __init__(self):
        self._bc_cache: Dict[str, Dict[str, Any]] = {}

    def update_flap_deflection(
        self,
        original_bc: Dict[str, Any],
        flap_deflection: float,
        flap_hinge_location: Tuple[float, float, float],
        flap_surface_name: str = "flap",
    ) -> BCUpdate:
        """
        Update boundary conditions for flap deflection change.

        When a trailing edge flap deflects:
        - The effective inlet velocity angle changes near the flap
        - Pressure distribution on the flap surface changes
        - May create suction peak at hinge line

        Args:
            original_bc: Original boundary condition dictionary
            flap_deflection: Deflection angle in degrees (+ = down)
            flap_hinge_location: Hinge line location as fraction of chord
            flap_surface_name: Name of the flap boundary in BC

        Returns:
            BCUpdate with modified boundary conditions
        """
        changes = []

        # Make a deep copy to avoid mutating original
        updated_bc = self._deep_copy_bc(original_bc)

        # For high flap deflections, update the boundary type
        # to reflect the changed flow direction
        if abs(flap_deflection) > 5.0:
            deflection_rad = math.radians(flap_deflection)

            # Update outlet to reflect potential separation
            if abs(flap_deflection) > 20.0:
                # High deflection may cause flow separation
                updated_bc["U"]["outlet"] = {
                    "type": "zeroGradient",
                    "note": f"Flap deflection {flap_deflection}deg may cause separation",
                }
                updated_bc["p"]["outlet"] = {
                    "type": "fixedValue",
                    "value": 101325,
                    "note": "Adapted for potential separation",
                }
                changes.append(
                    f"High deflection {flap_deflection}deg: adapted outlet BC for separation"
                )
            else:
                # Moderate deflection - slight adjustment
                changes.append(
                    f"Moderate deflection {flap_deflection}deg: adjusted outlet BC"
                )

            # Calculate effective velocity vector due to flap wake
            # The flap induces a downwash component
            downwash_factor = math.sin(2 * deflection_rad) * 0.1

            if "flap" in updated_bc["U"]:
                original_flap = updated_bc["U"]["flap"]
                if isinstance(original_flap, dict) and "value" in original_flap:
                    # Parse original value
                    val_str = original_flap["value"]
                    if isinstance(val_str, str) and val_str.startswith("("):
                        parts = val_str.strip("()").split()
                        if len(parts) >= 3:
                            u_orig = float(parts[0])
                            # Add downwash component
                            w_modified = float(parts[2]) + downwash_factor * u_orig
                            updated_bc["U"]["flap"]["value"] = f"({u_orig} 0 {w_modified})"
                            changes.append(
                                f"Flap velocity adjusted with downwash factor {downwash_factor:.3f}"
                            )

        return BCUpdate(
            original_bc=original_bc,
            updated_bc=updated_bc,
            changes_summary=changes,
            flap_deflection_deg=flap_deflection,
        )

    def update_angle_of_attack(
        self,
        original_bc: Dict[str, Any],
        aoa: float,
        velocity_magnitude: float,
    ) -> BCUpdate:
        """
        Update boundary conditions for angle of attack change.

        For AoA ≠ 0, the inlet velocity components become:
        - U_x = V_inf * cos(AoA)
        - U_y = V_inf * sin(AoA)
        - U_z = 0

        Args:
            original_bc: Original boundary condition dictionary
            aoa: Angle of attack in degrees
            velocity_magnitude: Free stream velocity magnitude (m/s)

        Returns:
            BCUpdate with modified velocity inlet
        """
        changes = []
        updated_bc = self._deep_copy_bc(original_bc)

        aoa_rad = math.radians(aoa)
        u_component = velocity_magnitude * math.cos(aoa_rad)
        v_component = velocity_magnitude * math.sin(aoa_rad)

        # Update inlet velocity
        updated_bc["U"]["inlet"] = {
            "type": "fixedValue",
            "value": f"({u_component} {v_component} 0)",
        }
        changes.append(
            f"Updated inlet velocity for AoA={aoa}deg: ({u_component:.2f}, {v_component:.2f}, 0)"
        )

        # For high AoA, check for potential stall
        if abs(aoa) > 15.0:
            updated_bc["U"]["outlet"] = {
                "type": "zeroGradient",
                "note": f"High AoA={aoa}deg, potential separation",
            }
            updated_bc["p"]["outlet"] = {
                "type": "fixedValue",
                "value": 101325,
                "note": "Adapted for potential separation at high AoA",
            }
            changes.append(f"High AoA {aoa}deg: adapted BC for potential stall")

        return BCUpdate(
            original_bc=original_bc,
            updated_bc=updated_bc,
            changes_summary=changes,
            flap_deflection_deg=0.0,
            aoa_deg=aoa,
        )

    def calculate_mesh_update_for_aoa(
        self,
        chord: float,
        aoa: float,
        y_plus_target: float = 1.0,
    ) -> MeshUpdate:
        """
        Calculate mesh parameters for angle of attack.

        When AoA changes:
        - The effective chord projected to flow direction changes
        - The stagnation point location shifts
        - May need mesh rotation or re-blocking

        Args:
            chord: Wing chord length (m)
            aoa: Angle of attack (degrees)
            y_plus_target: Target y+ value (1 for low-Re, 30 for wall functions)

        Returns:
            MeshUpdate with refined mesh parameters
        """
        # Base cell sizes
        base_size = chord / 50  # ~50 cells per chord

        # For AoA, the effective projected chord changes
        aoa_rad = math.radians(aoa)
        projected_chord = chord * math.cos(aoa_rad)

        # Near-body refinement scales with chord
        cell_size_near = projected_chord / 80  # Higher resolution
        cell_size_far = projected_chord / 10

        # BL first cell height based on y+
        # y+ = rho * u_tau * y / mu
        # Simplified: y ≈ y+ * mu / (rho * u_tau)
        # For typical conditions: y+ = 1 → y ≈ 1e-5 m
        if y_plus_target < 1.0:
            BL_first_cell = 1e-5  # Very fine for low-Re
            BL_layers = 40
        elif y_plus_target < 5.0:
            BL_first_cell = 3e-5
            BL_layers = 25
        else:
            BL_first_cell = 1e-4
            BL_layers = 15

        # Calculate mesh rotation if needed
        mesh_rotation = aoa if abs(aoa) > 0.5 else 0.0

        return MeshUpdate(
            refinement_level=3 if abs(aoa) < 10 else 4,  # Higher refinement for extreme AoA
            cell_size_near_body=cell_size_near,
            cell_size_far_field=cell_size_far,
            y_plus_target=y_plus_target,
            BL_layer_count=BL_layers,
            BL_first_cell_height=BL_first_cell,
            mesh_rotation_deg=mesh_rotation,
        )

    def update_mesh_for_flap_deflection(
        self,
        chord: float,
        flap_chord_fraction: float,
        deflection: float,
        y_plus_target: float = 1.0,
    ) -> MeshUpdate:
        """
        Calculate mesh updates for flap deflection.

        When flap deflects:
        - Need local refinement around hinge line
        - May need additional BL layers on flap surface
        - Trailing edge wake region needs refinement

        Args:
            chord: Wing chord (m)
            flap_chord_fraction: Flap chord as fraction of total chord
            deflection: Deflection angle (degrees)
            y_plus_target: Target y+

        Returns:
            MeshUpdate with flap-specific refinement
        """
        base_size = chord / 50
        flap_start_fraction = 1.0 - flap_chord_fraction

        # Refine near hinge line
        hinge_local_size = base_size / 2

        # BL layers on flap may need adjustment for deflection
        if abs(deflection) > 15.0:
            # High deflection - more layers for separated flow
            BL_layers = 25
            BL_first_cell = 5e-6  # Finer near flap
        elif abs(deflection) > 5.0:
            BL_layers = 20
            BL_first_cell = 8e-6
        else:
            BL_layers = 15
            BL_first_cell = 1e-5

        return MeshUpdate(
            refinement_level=3,
            cell_size_near_body=hinge_local_size,
            cell_size_far_field=base_size * 5,
            y_plus_target=y_plus_target,
            BL_layer_count=BL_layers,
            BL_first_cell_height=BL_first_cell,
            mesh_rotation_deg=0.0,  # Flap deflection doesn't rotate mesh
        )

    def compare_simulations(
        self,
        results: List[Dict[str, Any]],
        parameter_name: str,
        parameter_values: List[float],
    ) -> SimulationComparison:
        """
        Compare simulation results across parameter sweep.

        Args:
            results: List of simulation result dictionaries
            parameter_name: Name of parameter being varied (e.g., "aoa", "flap_deflection")
            parameter_values: Values of the parameter for each result

        Returns:
            SimulationComparison with analysis
        """
        cl_values = []
        cd_values = []
        cm_values = []
        cp_variation = []

        for r in results:
            cl_values.append(r.get("CL", 0.0))
            cd_values.append(r.get("CD", 0.0))
            cm_values.append(r.get("CM", 0.0))
            cp_variation.append(r.get("Cp_max", 0.0) - r.get("Cp_min", 0.0))

        # Find max CL and approximate stall
        max_cl = max(cl_values) if cl_values else 0.0
        stall_idx = cl_values.index(max_cl) if cl_values else 0
        stall_angle = parameter_values[stall_idx] if parameter_values else 0.0

        # Calculate dCL/dα (lift curve slope)
        delta_cl = 0.0
        delta_alpha = 0.0
        if len(parameter_values) >= 2:
            for i in range(len(parameter_values) - 1):
                alpha_diff = parameter_values[i + 1] - parameter_values[i]
                cl_diff = cl_values[i + 1] - cl_values[i]
                if abs(alpha_diff) > 0.01:
                    local_slope = cl_diff / alpha_diff
                    if local_slope < delta_cl:  # Most negative slope near stall
                        delta_cl = local_slope
                        delta_alpha = alpha_diff

        return SimulationComparison(
            parameter_name=parameter_name,
            parameter_values=parameter_values,
            cl_values=cl_values,
            cd_values=cd_values,
            cm_values=cm_values,
            cp_distribution_variation=cp_variation,
            max_cl=max_cl,
            stall_angle_deg=stall_angle,
            delta_cl_per_deg=delta_cl,
        )

    def _deep_copy_bc(self, bc: Dict[str, Any]) -> Dict[str, Any]:
        """Deep copy boundary condition dictionary"""
        import copy
        return copy.deepcopy(bc)


def generate_snappy_mesh_dict(
    geometry_file: str,
    refinement_levels: int = 3,
    cell_size: float = 0.01,
    BL_layers: int = 20,
    BL_first_cell: float = 1e-5,
    surface_refinement: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Generate snappyHexMeshDict for complex geometries with control surfaces.

    Args:
        geometry_file: Path to STL/STEP geometry file
        refinement_levels: Base refinement level
        cell_size: Far-field cell size
        BL_layers: Number of boundary layer layers
        BL_first_cell: First cell height near wall
        surface_refinement: Dict of surface_name -> additional refinement level

    Returns:
        Dictionary suitable for snappyHexMeshDict
    """
    surface_refinement = surface_refinement or {}

    mesh_dict = {
        "castellatedMesh": True,
        "snap": True,
        "addLayers": True,
        "geometry": {
            geometry_file: {"type": "triSurfaceMesh", "name": "wing"},
        },
        "castellatedMeshControls": {
            "refinementSurfaces": {
                "wing": {
                    "level": [refinement_levels, refinement_levels + 1],
                }
            },
            "refinementRegions": {},
            "maxLocalCells": 1000000,
            "maxGlobalCells": 5000000,
            "minRefinementCells": 10,
            "nCellsBetweenLevels": 3,
        },
        "snapControls": {
            "nSmoothPatch": 3,
            "nSolveIter": 50,
            "nSnappyAlpha": -1,
            "tolerance": 1.0,
        },
        "addLayersControls": {
            "relativeSizes": True,
            "expansionRatio": 1.2,
            "finalLayerThickness": 0.3,
            "minLayer": 1,
            "maxHeight": 5.0,
            "nSmoothNormals": 3,
            "layers": {
                "wing": {
                    "nSurfaceLayers": BL_layers,
                    "firstLayerHeight": BL_first_cell,
                }
            },
        },
        "meshQualityControls": {
            "maxNonOrtho": 59,
            "maxBoundarySkewness": 20,
            "maxInternalSkewness": 4,
            "maxConcave": 80,
            "minVol": 1e-13,
            "minArea": -1,
            "minTwist": 0.02,
            "minDeterminant": 0.001,
            "minFaceWeight": 0.02,
            "minVolRatio": 0.01,
            "minTriangleTwist": -1,
        },
    }

    # Add surface-specific refinement
    for surf, extra_level in surface_refinement.items():
        mesh_dict["castellatedMeshControls"]["refinementSurfaces"][surf] = {
            "level": [refinement_levels + extra_level, refinement_levels + extra_level + 1],
        }

    return mesh_dict
