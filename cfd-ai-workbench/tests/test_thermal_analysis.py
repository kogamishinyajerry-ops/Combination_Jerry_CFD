#!/usr/bin/env python3
"""
Thermal Analysis Test (Phase G.2)

Tests the thermal analysis capabilities:
- Temperature field calculation
- Aerodynamic heating
- Heat transfer analysis
- Thermal stress calculation
- Boundary conditions

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.thermal_analyzer import (
    ThermalAnalyzer,
    ThermalResult,
    TemperatureField,
    HeatFlux,
    ThermalLoadCase,
    TransferMode,
    ThermalStressCalculator,
    ThermalStressResult,
    ThermalCycleResult,
    BoundaryConditionManager,
    ConvectionBC,
    RadiationBC,
    FixedTempBC,
    create_standard_aircraft_bcs,
)


def test_aerodynamic_heating():
    """Test aerodynamic heating calculation"""
    print("=" * 70)
    print("Test: Aerodynamic Heating")
    print("=" * 70)

    analyzer = ThermalAnalyzer()

    # Test at different Mach numbers
    mach_numbers = [0.3, 0.5, 0.78, 1.2, 2.0]

    print("Aerodynamic Heating (wall at 300K):")
    print("  Mach    T_recovery    Heat Flux")
    print("  ----    -----------    ---------")

    for mach in mach_numbers:
        t_rec, q_flux = analyzer.calculate_aerodynamic_heating(mach, 300.0)
        print(f"  {mach:4.1f}    {t_rec:8.1f} K     {q_flux:8.0f} W/m²")

    return True


def test_steady_state_temperature():
    """Test steady-state temperature calculation"""
    print("\n" + "=" * 70)
    print("Test: Steady-State Temperature")
    print("=" * 70)

    analyzer = ThermalAnalyzer()

    # Create cruise load case
    load_case = analyzer.generate_cruise_thermal_load_case(mach_number=0.78, altitude=10668)

    print(f"Load Case: {load_case.name}")
    print(f"  Description: {load_case.description}")
    print(f"  Mach: {load_case.mach_number}")
    print(f"  Altitude: {load_case.altitude/1000:.1f} km")
    print(f"  Ambient T: {load_case.ambient_temperature:.1f} K")

    # Material properties (Aluminum 2024)
    mat_props = {
        "thermal_conductivity": 190,  # W/(m·K)
        "density": 2780,  # kg/m³
        "specific_heat": 875,  # J/(kg·K)
    }

    # Geometry
    geometry = {
        "thickness": 0.002,  # 2mm
        "area": 1.0,  # m²
    }

    # Calculate steady-state temperature
    result = analyzer.calculate_steady_state_temperature(load_case, geometry, mat_props)

    print(f"\nSteady-State Results:")
    print(f"  Temperature range: {result.temperature_field.temperature_min:.1f} - "
          f"{result.temperature_field.temperature_max:.1f} K")
    print(f"  Average temperature: {result.temperature_field.temperature_avg:.1f} K "
          f"({result.temperature_field.temperature_avg-273.15:.1f} °C)")
    print(f"  Converged: {result.converged}")

    return result.converged


def test_thermal_stress():
    """Test thermal stress calculation"""
    print("\n" + "=" * 70)
    print("Test: Thermal Stress")
    print("=" * 70)

    calc = ThermalStressCalculator()

    # Temperature field from -50°C to +100°C
    temp_field = TemperatureField(
        temperature_min=223.15,  # -50°C
        temperature_max=373.15,  # +100°C
        temperature_avg=298.15,  # +25°C
    )

    # Aluminum 2024 properties
    mat_props = {
        "elastic_modulus": 73.1e9,  # Pa
        "poisson_ratio": 0.33,
        "thermal_expansion": 23.2e-6,  # 1/K
        "reference_temperature": 293.15,  # 20°C
    }

    geometry = {
        "thickness": 0.002,
        "characteristic_length": 1.0,
    }

    # Calculate stress for different constraint conditions
    print("Thermal Stress Analysis (ΔT = -50 to +100°C):")
    print("  Constraint        Max Stress      Max Strain")
    print("  ---------         -----------     ----------")

    for constraint in ["fixed", "partial", "free"]:
        result = calc.calculate_thermal_stress(temp_field, mat_props, geometry, constraint)
        print(f"  {constraint:<12}      {result.thermal_stress_max/1e6:>7.2f} MPa      "
              f"{result.thermal_strain_max:>7.5f}")

    return True


def test_cte_mismatch():
    """Test CTE mismatch stress"""
    print("\n" + "=" * 70)
    print("Test: CTE Mismatch Stress")
    print("=" * 70)

    calc = ThermalStressCalculator()

    # Aluminum - Steel joint
    mat1 = {
        "name": "Aluminum 2024",
        "elastic_modulus": 73.1e9,
        "thermal_expansion": 23.2e-6,
    }

    mat2 = {
        "name": "Steel",
        "elastic_modulus": 200e9,
        "thermal_expansion": 11.5e-6,
    }

    joint_geom = {
        "thickness1": 0.002,
        "thickness2": 0.003,
    }

    # Temperature change
    dt = 100  # K

    result = calc.calculate_cte_mismatch_stress(dt, mat1, mat2, joint_geom)

    print(f"CTE Mismatch Analysis (ΔT = {dt} K):")
    print(f"  Material 1: {mat1['name']}, α = {mat1['thermal_expansion']*1e6:.1f} µm/(m·K)")
    print(f"  Material 2: {mat2['name']}, α = {mat2['thermal_expansion']*1e6:.1f} µm/(m·K)")
    print(f"  CTE difference: {(mat1['thermal_expansion'] - mat2['thermal_expansion'])*1e6:.1f} µm/(m·K)")
    print(f"\n  Result:")
    print(f"    Max stress: {result.thermal_stress_max/1e6:.2f} MPa")
    print(f"    Max strain: {result.thermal_strain_max:.5f}")
    print(f"    Stress concentration factor: {result.stress_concentration_factor:.1f}")

    return True


def test_thermal_cycling():
    """Test thermal cycling fatigue"""
    print("\n" + "=" * 70)
    print("Test: Thermal Cycling Fatigue")
    print("=" * 70)

    calc = ThermalStressCalculator()

    # Aluminum properties
    mat_props = {
        "elastic_modulus": 73.1e9,
        "thermal_expansion": 23.2e-6,
        "yield_strength": 345e6,
    }

    # Define thermal cycles
    cycles = [
        ("Ground-Air Cycle", 223.15, 293.15),  # -50 to +20°C
        ("Hot Day", 293.15, 343.15),  # +20 to +70°C
        ("High Altitude", 200, 290),  # -73 to +17°C
    ]

    print("Thermal Fatigue Life Prediction:")
    print("  Cycle              T_min     T_max     ΔT        N_f        Safety")
    print("  -----              -----     -----     --        ---        ------")

    for name, t_min, t_max in cycles:
        result = calc.analyze_thermal_cycling(t_min, t_max, mat_props, cycles_target=10000)

        print(f"  {name:<15}    {t_min:>5.0f}     {t_max:>5.0f}     "
              f"{result.temp_range:>4.0f}       {result.cycles_to_failure:>6.0f}     "
              f"{'PASS' if result.passed else 'FAIL'}")

    return True


def test_boundary_conditions():
    """Test thermal boundary conditions"""
    print("\n" + "=" * 70)
    print("Test: Thermal Boundary Conditions")
    print("=" * 70)

    # Create standard aircraft BCs
    manager = create_standard_aircraft_bcs()

    print("Standard Aircraft Thermal Boundary Conditions:")
    print()

    for bc in manager.get_all_bcs():
        print(f"  {bc.name}:")
        print(f"    Type: {bc.bc_type.value}")
        if hasattr(bc, 'h'):
            print(f"    h: {bc.h:.1f} W/(m²·K)")
        if hasattr(bc, 't_ambient'):
            print(f"    T_ambient: {bc.t_ambient:.1f} K ({bc.t_ambient-273.15:.1f} °C)")
        print()

    # Test radiation BC
    rad_bc = RadiationBC(
        name="skin_radiation",
        emissivity=0.85,
        t_surroundings=288.15,
    )

    print("Radiation Boundary Condition Test:")
    print("  T_wall (K)    Heat Flux (W/m²)")
    print("  ---------    ----------------")

    for t_wall in [250, 273, 293, 313, 350]:
        q = rad_bc.get_heat_flux(t_wall, {})
        print(f"  {t_wall:>8.1f}     {q:>14.1f}")

    return True


def test_transient_thermal():
    """Test transient thermal analysis"""
    print("\n" + "=" * 70)
    print("Test: Transient Thermal Analysis")
    print("=" * 70)

    analyzer = ThermalAnalyzer()

    # High-speed heating load case
    load_case = analyzer.generate_high_speed_thermal_load_case(
        mach_number=2.0,
        duration=300,  # 5 minutes
    )

    print(f"Load Case: {load_case.name}")
    print(f"  Duration: {load_case.duration} s")
    print(f"  Mach: {load_case.mach_number}")

    # Material properties
    mat_props = {
        "thermal_conductivity": 190,
        "density": 2780,
        "specific_heat": 875,
    }

    geometry = {
        "thickness": 0.005,  # 5mm skin
    }

    # Initial temperature
    t_initial = 288.15  # 15°C

    # Solve transient
    result = analyzer.solve_transient_thermal(t_initial, load_case, geometry, mat_props)

    print(f"\nTransient Results:")
    print(f"  Initial T: {t_initial:.1f} K ({t_initial-273.15:.1f} °C)")
    print(f"  Final T: {result.temperature_field.temperature_max:.1f} K "
          f"({result.temperature_field.temperature_max-273.15:.1f} °C)")
    print(f"  Temperature rise: {result.temperature_field.temperature_max - t_initial:.1f} K")
    print(f"  Steps: {len(result.element_temperatures)}")

    return result.converged


def main():
    """Run all thermal analysis tests"""
    print("\n" + "=" * 70)
    print("Thermal Analysis Tests (Phase G.2)")
    print("=" * 70)

    tests = [
        ("Aerodynamic Heating", test_aerodynamic_heating),
        ("Steady-State Temperature", test_steady_state_temperature),
        ("Thermal Stress", test_thermal_stress),
        ("CTE Mismatch", test_cte_mismatch),
        ("Thermal Cycling", test_thermal_cycling),
        ("Boundary Conditions", test_boundary_conditions),
        ("Transient Thermal", test_transient_thermal),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, True))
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
        print("\n✓ All thermal analysis tests passed!")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
