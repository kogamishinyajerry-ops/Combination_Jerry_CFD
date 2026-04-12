#!/usr/bin/env python3
"""
CAD + Simulation Deep Understanding - Complete Demo

This demo shows the complete workflow from CAD geometry to OpenFOAM configuration.

Workflow:
1. Load STEP/IGES file
2. Parse topology (faces, edges, vertices)
3. Recognize airfoil features (NACA designation, leading/trailing edge)
4. Detect symmetry
5. Infer boundary conditions from geometry
6. Recommend turbulence model and solver
7. Generate OpenFOAM configuration dictionaries
8. Auto-reconfigure for parameter changes (Phase D)

Usage:
    python services/cad_sim_integrator/demo.py

Requirements:
    - cadquery
    - OpenCASCADE (via cadquery-ocp)
    - numpy
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.cad_sim_integrator import (
    CADSimIntegrator,
    AutoReconfigurator,
    generate_snappy_mesh_dict,
)


def create_test_wing():
    """Create a simple wing-like geometry for testing"""
    # Wing box
    wing = cq.Workplane().box(1.0, 0.12, 0.3)

    # Cylindrical leading edge
    le = cq.Workplane().center(-0.5, 0).workplane().circle(0.06).extrude(0.3)

    # Union
    wing = wing.union(le)
    return wing.val()


def create_flap_geometry():
    """Create a wing with a flap geometry"""
    # Main wing body
    wing = cq.Workplane().box(1.0, 0.1, 0.25)

    # Leading edge
    le = cq.Workplane().center(-0.5, 0).workplane().circle(0.05).extrude(0.25)
    wing = wing.union(le)

    # Trailing edge flap (simplified as a separate box)
    flap = cq.Workplane().center(0.4, 0).box(0.15, 0.08, 0.25)
    wing = wing.union(flap)

    return wing.val()


def main():
    print("=" * 70)
    print("CAD + Simulation Deep Understanding - Integration Demo")
    print("=" * 70)

    integrator = CADSimIntegrator()
    reconfig = AutoReconfigurator()

    # Demo 1: Simple wing
    print("\n[Demo 1] Simple Wing Geometry")
    print("-" * 40)

    wing = create_test_wing()
    cq.exporters.export(wing, "/tmp/demo_wing.step")

    result = integrator.analyze(
        cad_file="/tmp/demo_wing.step",
        case_description="Transonic flight at Mach 0.85",
        velocity=280.0,
        mach_number=0.85,
    )

    print(f"  Geometry: {result.geometry_type}")
    print(f"  NACA: {result.naca_designation}")
    print(f"  Chord: {result.chord_length:.3f} m")
    print(f"  BC regions: {len(result.boundary_conditions)}")
    print(f"  Turbulence: {result.turbulence_model.split('(')[0].strip()}")
    print(f"  Solver: {result.solver.split('(')[0].strip()}")

    # Demo 2: Wing with flap
    print("\n[Demo 2] Wing with Trailing Edge Flap")
    print("-" * 40)

    wing_flap = create_flap_geometry()
    cq.exporters.export(wing_flap, "/tmp/demo_flap.step")

    result2 = integrator.analyze(
        cad_file="/tmp/demo_flap.step",
        case_description="Landing configuration, flap down 30 degrees",
        velocity=70.0,  # Landing speed
        mach_number=0.2,
    )

    print(f"  Geometry: {result2.geometry_type}")
    print(f"  Chord: {result2.chord_length:.3f} m")
    print(f"  BC regions: {len(result2.boundary_conditions)}")
    print(f"  Turbulence: {result2.turbulence_model.split('(')[0].strip()}")
    print(f"  Solver: {result2.solver.split('(')[0].strip()}")

    # Demo 3: Auto-Reconfiguration for Flap Deflection
    print("\n[Demo 3] Auto-Reconfiguration - Flap Deflection")
    print("-" * 40)

    # Simulate changing flap from 0 to 30 degrees
    original_bc = result.openfoam_config.boundary_conditions

    bc_update = reconfig.update_flap_deflection(
        original_bc=original_bc,
        flap_deflection=30.0,
        flap_hinge_location=(0.85, 0, 0),  # Near trailing edge
    )

    print(f"  Flap deflection: {bc_update.flap_deflection_deg} degrees")
    print(f"  BC changes made: {len(bc_update.changes_summary)}")
    for change in bc_update.changes_summary:
        print(f"    - {change}")

    # Demo 4: Auto-Reconfiguration for Angle of Attack
    print("\n[Demo 4] Auto-Reconfiguration - Angle of Attack")
    print("-" * 40)

    aoa_update = reconfig.update_angle_of_attack(
        original_bc=original_bc,
        aoa=5.0,
        velocity_magnitude=280.0,
    )

    print(f"  Angle of attack: {aoa_update.aoa_deg} degrees")
    print(f"  BC changes made: {len(aoa_update.changes_summary)}")
    for change in aoa_update.changes_summary:
        print(f"    - {change}")

    # Demo 5: Mesh Update for AoA
    print("\n[Demo 5] Mesh Configuration for AoA")
    print("-" * 40)

    mesh_update = reconfig.calculate_mesh_update_for_aoa(
        chord=result.chord_length,
        aoa=5.0,
        y_plus_target=1.0,
    )

    print(f"  Refinement level: {mesh_update.refinement_level}")
    print(f"  Near-body cell size: {mesh_update.cell_size_near_body:.4f} m")
    print(f"  Far-field cell size: {mesh_update.cell_size_far_field:.4f} m")
    print(f"  BL layers: {mesh_update.BL_layer_count}")
    print(f"  First cell height: {mesh_update.BL_first_cell_height:.2e} m")
    print(f"  Mesh rotation: {mesh_update.mesh_rotation_deg} degrees")

    # Demo 6: SnappyHexMesh Configuration
    print("\n[Demo 6] SnappyHexMesh Configuration")
    print("-" * 40)

    mesh_dict = generate_snappy_mesh_dict(
        geometry_file="wing.stl",
        refinement_levels=3,
        cell_size=0.01,
        BL_layers=20,
        BL_first_cell=1e-5,
        surface_refinement={"flap": 1, "leading_edge": 2},
    )

    print(f"  Castellated mesh: {mesh_dict['castellatedMesh']}")
    print(f"  Add layers: {mesh_dict['addLayers']}")
    print(f"  Max local cells: {mesh_dict['castellatedMeshControls']['maxLocalCells']}")
    print(f"  BL expansion ratio: {mesh_dict['addLayersControls']['expansionRatio']}")

    # Demo 7: Simulation Comparison
    print("\n[Demo 7] Parameter Sweep Comparison")
    print("-" * 40)

    # Simulate AoA sweep results
    mock_results = [
        {"CL": 0.5, "CD": 0.02, "CM": -0.1, "Cp_max": 0.5, "Cp_min": -1.0},
        {"CL": 0.8, "CD": 0.025, "CM": -0.12, "Cp_max": 0.6, "Cp_min": -1.2},
        {"CL": 1.1, "CD": 0.035, "CM": -0.15, "Cp_max": 0.8, "Cp_min": -1.5},
        {"CL": 1.3, "CD": 0.05, "CM": -0.18, "Cp_max": 1.0, "Cp_min": -2.0},
        {"CL": 1.2, "CD": 0.08, "CM": -0.2, "Cp_max": 1.2, "Cp_min": -2.5},
    ]
    aoa_values = [0.0, 2.0, 4.0, 6.0, 8.0]

    comparison = reconfig.compare_simulations(
        results=mock_results,
        parameter_name="aoa",
        parameter_values=aoa_values,
    )

    print(f"  Parameter: {comparison.parameter_name}")
    print(f"  Max CL: {comparison.max_cl:.2f}")
    print(f"  Stall angle: {comparison.stall_angle_deg} degrees")
    print(f"  dCL/dα near stall: {comparison.delta_cl_per_deg:.3f}")

    print("\n" + "=" * 70)
    print("Demo Complete - All Phase D Features Demonstrated!")
    print("=" * 70)

    # Show OpenFOAM config for demo 1
    print("\n[OpenFOAM Boundary Conditions - Demo 1]")
    print("-" * 40)
    foam = result.openfoam_config
    print(f"U inlet: {foam.boundary_conditions['U']['inlet']}")
    print(f"p inlet: {foam.boundary_conditions['p']['inlet']}")
    print(f"k inlet: {foam.boundary_conditions['k']['inlet']}")
    print(f"omega inlet: {foam.boundary_conditions['omega']['inlet']}")


if __name__ == "__main__":
    main()
