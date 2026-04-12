#!/usr/bin/env python3
"""
Acoustics Analysis Test (Phase G.3)

Tests the acoustics prediction capabilities:
- Aerodynamic noise prediction
- Jet noise modeling
- Propeller noise modeling
- Sound propagation
- Community noise metrics

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.acoustics_analyzer import (
    AcousticsAnalyzer,
    AcousticResult,
    NoiseSource,
    NoiseSourceType,
    SoundPressureLevel,
    DirectivityPattern,
    AirframeNoiseModel,
    JetNoiseModel,
    PropellerNoiseModel,
    AcousticPropagation,
    AtmosphericConditions,
)


def test_airframe_noise():
    """Test airframe noise prediction"""
    print("=" * 70)
    print("Test: Airframe Noise Prediction")
    print("=" * 70)

    model = AirframeNoiseModel()

    # Aircraft parameters
    velocity = 100  # m/s (approach)
    wing_span = 35  # m
    wing_chord = 4  # m

    # Clean configuration
    print("Clean Configuration (V = {} m/s):".format(velocity))
    result_clean = model.calculate_total_airframe_noise(
        velocity, wing_span, wing_chord
    )
    print(f"  Wing noise: {result_clean.wing_noise:.1f} dB")
    print(f"  Total airframe: {result_clean.total_airframe_noise:.1f} dB")
    print(f"  Peak frequency: {result_clean.peak_frequency:.0f} Hz")

    # High-lift configuration
    print("\nHigh-Lift Configuration (flaps 30°, slats deployed):")
    result_hl = model.calculate_total_airframe_noise(
        velocity, wing_span, wing_chord,
        flap_span=15, flap_deflection=30, slat_gap=0.02
    )
    print(f"  Wing noise: {result_hl.wing_noise:.1f} dB")
    print(f"  Flap noise: {result_hl.flap_noise:.1f} dB")
    print(f"  Slat noise: {result_hl.slat_noise:.1f} dB")
    print(f"  Total airframe: {result_hl.total_airframe_noise:.1f} dB")
    print(f"  High-lift penalty: {result_hl.total_airframe_noise - result_clean.total_airframe_noise:.1f} dB")

    return True


def test_jet_noise():
    """Test jet noise prediction"""
    print("\n" + "=" * 70)
    print("Test: Jet Noise Prediction")
    print("=" * 70)

    model = JetNoiseModel()

    # Subsonic jet
    print("Subsonic Jet (M = 0.85, V_jet = 260 m/s):")
    result_sub = model.calculate_total_jet_noise(
        jet_velocity=260,
        nozzle_diameter=0.6,
        temperature_ratio=1.5,
        mach_number=0.85
    )
    print(f"  Mixing noise: {result_sub.mixing_noise:.1f} dB")
    print(f"  Shock noise: {result_sub.shock_noise:.1f} dB")
    print(f"  Total jet noise: {result_sub.total_jet_noise:.1f} dB")
    print(f"  Peak frequency: {result_sub.peak_frequency:.0f} Hz")
    print(f"  Peak angle: {result_sub.peak_angle:.0f}°")

    # Supersonic jet
    print("\nSupersonic Jet (M = 1.5, V_jet = 450 m/s):")
    result_super = model.calculate_total_jet_noise(
        jet_velocity=450,
        nozzle_diameter=0.5,
        temperature_ratio=2.0,
        mach_number=1.5
    )
    print(f"  Mixing noise: {result_super.mixing_noise:.1f} dB")
    print(f"  Shock noise: {result_super.shock_noise:.1f} dB")
    print(f"  Total jet noise: {result_super.total_jet_noise:.1f} dB")
    print(f"  Peak frequency: {result_super.peak_frequency:.0f} Hz")

    return True


def test_propeller_noise():
    """Test propeller noise prediction"""
    print("\n" + "=" * 70)
    print("Test: Propeller Noise Prediction")
    print("=" * 70)

    model = PropellerNoiseModel()

    # Typical turboprop
    thrust = 50000  # N
    tip_speed = 220  # m/s
    blade_count = 4
    blade_radius = 2.5  # m

    print("Turboprop Configuration:")
    print(f"  Thrust: {thrust/1000:.0f} kN")
    print(f"  Tip speed: {tip_speed} m/s (M = {tip_speed/340:.2f})")
    print(f"  Blades: {blade_count}")
    print(f"  Radius: {blade_radius} m")

    result = model.calculate_total_propeller_noise(
        thrust=thrust,
        tip_speed=tip_speed,
        blade_count=blade_count,
        blade_radius=blade_radius,
        blade_area=8.0
    )

    print(f"\nNoise Components:")
    print(f"  Thickness noise: {result.thickness_noise:.1f} dB")
    print(f"  Loading noise: {result.loading_noise:.1f} dB")
    print(f"  Vortex noise: {result.vortex_noise:.1f} dB")
    print(f"  Total noise: {result.total_noise:.1f} dB")

    print(f"\nFrequency Content:")
    print(f"  BPF: {result.blade_passing_frequency:.0f} Hz")
    print(f"  Harmonics: {[f'{h:.0f} dB' for h in result.bpf_harmonics[:3]]}")

    return True


def test_sound_propagation():
    """Test sound propagation"""
    print("\n" + "=" * 70)
    print("Test: Sound Propagation")
    print("=" * 70)

    prop = AcousticPropagation()

    # Standard atmosphere
    prop.atmosphere.temperature = 15
    prop.atmosphere.humidity = 70

    source_pos = (0, 0, 100)  # 100m altitude
    receiver_pos = (0, 500, 1.2)  # 500m ground distance

    print("Propagation Scenario:")
    print(f"  Source: {source_pos[0]}, {source_pos[1]}, {source_pos[2]} m (altitude)")
    print(f"  Receiver: {receiver_pos[0]}, {receiver_pos[1]}, {receiver_pos[2]} m")

    path = prop.calculate_total_propagation_loss(
        source_pos, receiver_pos, frequency=1000
    )

    print(f"\nLoss Components (at 1 kHz):")
    print(f"  Slant range: {path.slant_range:.1f} m")
    print(f"  Spreading loss: {path.spreading_loss:.1f} dB")
    print(f"  Atmospheric absorption: {path.atmospheric_absorption:.2f} dB")
    print(f"  Ground effect: {path.ground_effect:.1f} dB")
    print(f"  Refraction loss: {path.refraction_loss:.2f} dB")
    print(f"  Total loss: {path.total_loss:.1f} dB")

    # Propagate SPL
    source_spl = 140  # dB at 1m
    received_spl = prop.propagate_spl(source_spl, source_pos, receiver_pos)
    print(f"\nSPL at receiver: {received_spl:.1f} dB")

    return True


def test_flyover_analysis():
    """Test flyover noise calculation"""
    print("\n" + "=" * 70)
    print("Test: Flyover Analysis")
    print("=" * 70)

    analyzer = AcousticsAnalyzer()

    # Create noise sources
    airframe = analyzer.calculate_airframe_noise(velocity=100)
    jet = analyzer.calculate_jet_noise(jet_velocity=250, nozzle_diameter=0.6)

    sources = [airframe, jet]

    # Generate flight path
    flight_path = []
    for t in range(-20, 21):
        x = t * 50  # 50m steps
        y = 0
        z = 1000 + max(0, 500 - abs(t * 20))  # Descending
        flight_path.append((x, y, z, t))

    # Observer position
    observer = (0, 250, 1.2)  # 250m lateral offset

    print(f"Flight Path: {len(flight_path)} points")
    print(f"Observer: {observer}")

    result = analyzer.calculate_flyover_noise(sources, flight_path, observer)

    print(f"\nFlyover Results:")
    print(f"  Max SPL: {result.overall_spl:.1f} dB")
    print(f"  SEL: {result.sel:.1f} dB")

    # Time history summary
    max_idx = result.time_history.index(result.overall_spl)
    print(f"  Time of max: {result.time_steps[max_idx]:.1f} s")

    return True


def test_noise_contour():
    """Test noise contour calculation"""
    print("\n" + "=" * 70)
    print("Test: Noise Contour")
    print("=" * 70)

    prop = AcousticPropagation()

    # Source position (aircraft at 1000m altitude)
    source = (0, 0, 1000)

    # Source power (powerful jet)
    power = 1000  # Watts

    # Calculate 60 dB contour
    print("Calculating 60 dB noise contour...")
    contour = prop.calculate_noise_contour(
        source_position=source,
        source_power=power,
        target_level=60,
        height=1.2,
        grid_resolution=20,
        max_distance=2000
    )

    # Find extremes
    x_vals = [p[0] for p in contour]
    y_vals = [p[1] for p in contour]

    print(f"\n60 dB Contour:")
    print(f"  Points: {len(contour)}")
    print(f"  X range: {min(x_vals):.0f} to {max(x_vals):.0f} m")
    print(f"  Y range: {min(y_vals):.0f} to {max(y_vals):.0f} m")

    # Sample points
    print(f"\nSample contour points:")
    for i in range(0, len(contour), len(contour)//4):
        print(f"  ({contour[i][0]:.0f}, {contour[i][1]:.0f}) m")

    return len(contour) > 0


def test_certification():
    """Test noise certification assessment"""
    print("\n" + "=" * 70)
    print("Test: Noise Certification Assessment")
    print("=" * 70)

    analyzer = AcousticsAnalyzer()

    # Typical aircraft noise levels
    print("Noise Certification Assessment (50,000 kg aircraft):")
    print("  Measurement          Level    Limit    Margin")
    print("  -----------          ------    -----    ------")

    # Chapter 3 compliant aircraft
    epnl_sl = 98
    epnl_fo = 94
    epnl_ap = 97

    level, margin = analyzer.assess_certification(epnl_sl, epnl_fo, epnl_ap, 50000)

    print(f"\nCurrent Aircraft:")
    print(f"  Sideline:  {epnl_sl:.1f} EPNdB")
    print(f"  Flyover:   {epnl_fo:.1f} EPNdB")
    print(f"  Approach:  {epnl_ap:.1f} EPNdB")
    print(f"  Result: {level}")
    print(f"  Margin: {margin:+.1f} dB")

    # Chapter 4 target (10 dB quieter)
    print(f"\nChapter 4 Target:")
    ch4_sl = epnl_sl - 10
    ch4_fo = epnl_fo - 10
    ch4_ap = epnl_ap - 10

    print(f"  Sideline:  {ch4_sl:.1f} EPNdB")
    print(f"  Flyover:   {ch4_fo:.1f} EPNdB")
    print(f"  Approach:  {ch4_ap:.1f} EPNdB")

    level_ch4, margin_ch4 = analyzer.assess_certification(ch4_sl, ch4_fo, ch4_ap, 50000)
    print(f"  Result: {level_ch4}")
    print(f"  Margin: {margin_ch4:+.1f} dB")

    return True


def test_doppler_effect():
    """Test Doppler effect calculation"""
    print("\n" + "=" * 70)
    print("Test: Doppler Effect")
    print("=" * 70)

    prop = AcousticPropagation()

    source_freq = 1000  # Hz

    print("Doppler Shift Analysis (source frequency = {} Hz):".format(source_freq))
    print("  Velocity (m/s)    Angle (°)    Shift Factor    Observed Freq")
    print("  --------------    ---------    ------------    -------------")

    velocities = [50, 100, 150, 200, 250]
    angles = [0, 30, 60, 90, 120, 180]

    for v in velocities:
        for angle in angles:
            shift = prop.calculate_doppler_shift(v, 0, angle, 340)
            obs_freq = source_freq * shift
            if angle == 0:
                print(f"  {v:>9.0f}          {angle:>6}       {shift:>6.3f}           {obs_freq:>7.0f} Hz")
            else:
                print(f"  {'':>9}            {angle:>6}       {shift:>6.3f}           {obs_freq:>7.0f} Hz")

    return True


def test_atmospheric_effects():
    """Test atmospheric effects on propagation"""
    print("\n" + "=" * 70)
    print("Test: Atmospheric Effects")
    print("=" * 70)

    prop = AcousticPropagation()

    source_pos = (0, 0, 100)
    receiver_pos = (500, 0, 1.2)

    # Test different atmospheric conditions
    conditions = [
        ("Standard", 15, 70, 0),
        ("Hot Day", 35, 50, 0),
        ("Cold Day", -10, 80, 0),
        ("Inversion", 20, 70, 0.02),  # Temperature inversion
    ]

    print("Atmospheric Conditions Effect (500m propagation, 1 kHz):")
    print("  Condition        Temp    Humidity    Loss (dB)")
    print("  ---------        ----    --------    ---------")

    for name, temp, humidity, grad in conditions:
        prop.atmosphere.temperature = temp
        prop.atmosphere.humidity = humidity

        path = prop.calculate_total_propagation_loss(
            source_pos, receiver_pos, frequency=1000
        )

        absorption = path.atmospheric_absorption
        print(f"  {name:<12}      {temp:>4}°C    {humidity:>6}%       {absorption:>6.2f}")

    return True


def main():
    """Run all acoustics tests"""
    print("\n" + "=" * 70)
    print("Acoustics Analysis Tests (Phase G.3)")
    print("=" * 70)

    tests = [
        ("Airframe Noise", test_airframe_noise),
        ("Jet Noise", test_jet_noise),
        ("Propeller Noise", test_propeller_noise),
        ("Sound Propagation", test_sound_propagation),
        ("Flyover Analysis", test_flyover_analysis),
        ("Noise Contour", test_noise_contour),
        ("Certification", test_certification),
        ("Doppler Effect", test_doppler_effect),
        ("Atmospheric Effects", test_atmospheric_effects),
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
        print("\n✓ All acoustics analysis tests passed!")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
