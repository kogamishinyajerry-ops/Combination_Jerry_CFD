#!/usr/bin/env python3
"""
Structural Analysis Integration Test (Phase G.1)

Tests the new structural analysis capabilities:
- Material database and assignment
- FEM mesh generation
- Load case calculation
- Stress analysis

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.structural_analyzer import (
    MaterialDatabase,
    AircraftMaterial,
    FEMMeshGenerator,
    MeshSettings,
    ElementType,
    LoadCalculator,
    AerodynamicLoads,
    LoadCase,
    StressAnalyzer,
    StressResult,
    FailureCriterion,
)


def test_material_database():
    """Test material database and assignment"""
    print("=" * 70)
    print("Test: Material Database and Assignment")
    print("=" * 70)

    db = MaterialDatabase()

    # List all materials
    print(f"Available materials: {len(db.materials)}")
    for key, mat in db.materials.items():
        print(f"\n  {key}:")
        print(f"    Name: {mat.name}")
        print(f"    Category: {mat.category.value}")
        print(f"    E: {mat.elastic_modulus/1e9:.1f} GPa")
        print(f"    σ_y: {mat.yield_strength/1e6:.1f} MPa")
        print(f"    Density: {mat.density} kg/m³")

    # Test material assignment
    print(f"\n\nComponent Material Assignments:")

    components = [
        "wing_main", "fuselage", "horizontal_stabilizer",
        "vertical_stabilizer", "flap_trailing_edge",
        "landing_gear_strut", "nacelle",
    ]

    for comp in components:
        mat_assign = db.get_default_material_for_component(comp)
        print(f"  {comp:<25} → {mat_assign.material.designation:<12} "
              f"(t={mat_assign.thickness*1000:.1f}mm)")

    return True


def test_fem_mesh_generation():
    """Test FEM mesh generation"""
    print("\n" + "=" * 70)
    print("Test: FEM Mesh Generation")
    print("=" * 70)

    # Create simple face data for testing
    faces = [
        {
            "centroid": (0, 0, 0),
            "area": 4.0,
            "normal": (0, 0, 1),
            "face_bbox": (-1.0, -1.0, -0.01, 1.0, 1.0, 0.01),
        },
        {
            "centroid": (0, 0, 1.0),
            "area": 2.0,
            "normal": (0, 0, 1),
            "face_bbox": (-0.7, -0.7, 0.99, 0.7, 0.7, 1.01),
        },
    ]

    # Generate mesh
    mesh_gen = FEMMeshGenerator()
    fem_mesh = mesh_gen.generate_shell_mesh_from_faces(faces, "test_component")

    print(f"Mesh generated:")
    print(f"  Elements: {fem_mesh.get_element_count()}")
    print(f"  Nodes: {fem_mesh.get_node_count()}")
    print(f"  Element type: {fem_mesh.element_type.value}")

    # Check quality
    if fem_mesh.quality:
        q = fem_mesh.quality
        print(f"\nMesh quality:")
        print(f"  Avg aspect ratio: {q.avg_aspect_ratio:.2f}")
        print(f"  Min/Max aspect ratio: {q.min_aspect_ratio:.2f} / {q.max_aspect_ratio:.2f}")
        print(f"  Inverted elements: {q.inverted_elements}")
        print(f"  Quality acceptable: {q.is_acceptable(mesh_gen.settings)}")

    # Get bounds
    min_pt, max_pt = fem_mesh.calculate_bounds()
    print(f"\nMesh bounds:")
    print(f"  X: [{min_pt[0]:.3f}, {max_pt[0]:.3f}]")
    print(f"  Y: [{min_pt[1]:.3f}, {max_pt[1]:.3f}]")
    print(f"  Z: [{min_pt[2]:.3f}, {max_pt[2]:.3f}]")

    return fem_mesh.get_element_count() > 0


def test_load_calculation():
    """Test aerodynamic load calculation"""
    print("\n" + "=" * 70)
    print("Test: Load Case Calculation")
    print("=" * 70)

    calc = LoadCalculator()

    # Create baseline aerodynamic loads
    pressure_field = {"upper": -5000, "lower": 3000}  # Pa
    velocity = 100.0  # m/s

    aero_loads = calc.calculate_aerodynamic_loads(pressure_field, velocity)

    print(f"Baseline Aerodynamic Loads (V={velocity} m/s):")
    print(f"  Lift: {aero_loads.lift:.1f} N")
    print(f"  Drag: {aero_loads.drag:.1f} N")
    print(f"  Mach: {aero_loads.mach_number:.2f}")

    # Generate maneuver load cases
    print(f"\nManeuver Load Cases:")
    maneuver_cases = calc.generate_maneuver_load_cases(aero_loads)

    for case in maneuver_cases:
        print(f"  {case.name:<30} n={case.load_factor_n:>5.1f}")

    # Apply load factor
    print(f"\nLoad Factor Effect:")
    for n in [1.0, 2.5, -1.0]:
        scaled = calc.apply_load_factor(aero_loads, n)
        print(f"  n={n:4.1f}: Lift = {scaled.lift:.1f} N "
              f"({scaled.lift/aero_loads.lift:.1f}x)")

    return True


def test_stress_analysis():
    """Test stress analysis"""
    print("\n" + "=" * 70)
    print("Test: Stress Analysis")
    print("=" * 70)

    analyzer = StressAnalyzer()

    # Get material
    db = MaterialDatabase()
    material = db.materials["al_7075_t6"]

    print(f"Material: {material.name}")
    print(f"  Allowable tensile: {material.get_allowable_tensile_stress()/1e6:.1f} MPa")
    print(f"  Allowable shear: {material.get_allowable_shear_stress()/1e6:.1f} MPa")

    # Create geometry
    geometry = {
        "span": 10.0,
        "chord": 2.0,
        "thickness": 0.005,  # 5mm
    }

    # Create load case
    load_case = LoadCase(
        name="Positive_Maneuver",
        load_case_type="maneuver",
        load_factor_n=2.5,
        point_loads=[((0, 0, 0), (100000, 0, 0))],  # 100kN lift
    )

    print(f"\nLoad Case: {load_case.name}")
    print(f"  Load factor: {load_case.load_factor_n}")
    print(f"  Applied lift: {load_case.point_loads[0][1][0]/1000:.1f} kN")

    # Calculate stress
    stress_result = analyzer.calculate_stress_from_loads(
        load_case, geometry, material
    )

    print(f"\nStress Analysis Results:")
    print(f"  von Mises stress: {stress_result.von_mises_max/1e6:.2f} MPa")
    print(f"  Bending stress (σ₁): {stress_result.sigma_1/1e6:.2f} MPa")
    print(f"  Shear stress (τ): {stress_result.tau_xy_max/1e6:.2f} MPa")
    print(f"  Factor of safety: {stress_result.factor_of_safety:.2f}")
    print(f"  Utilization: {stress_result.utilization:.1%}")
    print(f"  Passed: {stress_result.passed}")

    # Test stress concentration detection
    print(f"\nStress Concentration Detection:")

    geometry_with_holes = {
        **geometry,
        "holes": [
            {"location": (2.0, 0, 0), "diameter": 0.05},
            {"location": (5.0, 0, 0), "diameter": 0.03},
        ],
        "fillets": [
            {"location": (1.0, 0, 0), "radius": 0.01},
        ],
    }

    concentrations = analyzer.detect_stress_concentrations(
        geometry_with_holes, stress_result
    )

    print(f"  Detected {len(concentrations)} stress concentrations:")
    for sc in concentrations:
        print(f"    • {sc.cause} at {sc.location}")
        print(f"      Kt = {sc.concentration_factor:.2f}, "
              f"σ_max = {sc.max_stress/1e6:.2f} MPa")

    return stress_result.passed


def test_composite_failure():
    """Test composite failure analysis"""
    print("\n" + "=" * 70)
    print("Test: Composite Failure Analysis")
    print("=" * 70)

    analyzer = StressAnalyzer()

    # Composite stresses (MPa converted to Pa)
    stresses = {
        "sigma_x": 500e6,
        "sigma_y": 20e6,
        "tau_xy": 30e6,
    }

    # Composite strengths (Pa)
    strengths = {
        "Xt": 1500e6,  # Longitudinal tensile
        "Xc": 1200e6,  # Longitudinal compressive
        "Yt": 50e6,   # Transverse tensile
        "Yc": 200e6,  # Transverse compressive
        "S": 70e6,    # Shear
    }

    print("Composite Stress State:")
    print(f"  σx = {stresses['sigma_x']/1e6:.1f} MPa")
    print(f"  σy = {stresses['sigma_y']/1e6:.1f} MPa")
    print(f"  τxy = {stresses['tau_xy']/1e6:.1f} MPa")

    print("\nMaterial Strengths:")
    print(f"  Xt = {strengths['Xt']/1e6:.0f} MPa")
    print(f"  Yt = {strengths['Yt']/1e6:.0f} MPa")
    print(f"  S  = {strengths['S']/1e6:.0f} MPa")

    # Test different failure criteria
    criteria = [
        FailureCriterion.TSAI_HILL,
        FailureCriterion.TSAI_WU,
        FailureCriterion.MAX_STRAIN,
    ]

    for criterion in criteria:
        result = analyzer.calculate_composite_failure(
            stresses, strengths, criterion
        )
        print(f"\n  {criterion.value}:")
        print(f"    Utilization: {result.utilization:.3f}")
        print(f"    Reserve: {result.reserve_factor:.3f}")
        print(f"    Passed: {result.passed}")

    return True


def main():
    """Run all structural analysis tests"""
    print("\n" + "=" * 70)
    print("Structural Analysis Integration Tests (Phase G.1)")
    print("=" * 70)

    tests = [
        ("Material Database", test_material_database),
        ("FEM Mesh Generation", test_fem_mesh_generation),
        ("Load Calculation", test_load_calculation),
        ("Stress Analysis", test_stress_analysis),
        ("Composite Failure", test_composite_failure),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ {name} failed: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"  {name:<30} {status}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n✓ All structural analysis tests passed!")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
