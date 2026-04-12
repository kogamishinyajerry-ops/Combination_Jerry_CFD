"""
Acoustics Analyzer (Phase G.3)

Performs acoustics analysis for aircraft.

Features:
1. Aerodynamic noise prediction (airframe, landing gear, flaps)
2. Propulsion noise modeling (jet, propeller, fan)
3. Sound pressure level calculation
4. Directivity patterns
5. Frequency spectrum analysis
6. Community noise metrics (EPNL, SEL)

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


class NoiseSourceType(Enum):
    """Types of noise sources"""
    AIRFRAME = "airframe"  # General airframe noise
    LANDING_GEAR = "landing_gear"  # Landing gear noise
    HIGH_LIFT = "high_lift"  # Flaps/slats noise
    JET = "jet"  # Jet exhaust noise
    PROPELLER = "propeller"  # Propeller noise
    FAN = "fan"  # Turbofan fan noise
    CORE = "core"  # Engine core noise
    AIRFLOW = "airflow"  # General airflow noise


@dataclass
class SoundPressureLevel:
    """Sound pressure level data"""

    # Overall levels
    overall_spl: float = 0.0  # dB
    a_weighted_spl: float = 0.0  # dBA

    # Frequency bands (1/3 octave)
    frequency_bands: List[float] = field(default_factory=list)  # Hz
    band_levels: List[float] = field(default_factory=list)  # dB

    # Perceived noise level
    pnl: float = 0.0  # PNdB
    pnlm: float = 0.0  # Maximum PN dB
    epnl: float = 0.0  # EPNdB (Effective PN dB)

    # Tone-corrected
    tpnL: float = 0.0  # Tone-corrected PN dB

    def add_db(self, level1: float, level2: float) -> float:
        """Add two dB levels logarithmically"""
        if level1 < level2:
            level1, level2 = level2, level1
        return level1 + 10 * math.log10(1 + 10**((level2 - level1) / 10))

    def get_total_spl(self) -> float:
        """Get total SPL from frequency bands"""
        if not self.band_levels:
            return self.overall_spl

        total = 0.0
        for level in self.band_levels:
            total += 10 ** (level / 10)
        return 10 * math.log10(total) if total > 0 else 0


@dataclass
class DirectivityPattern:
    """Directivity pattern for noise source"""

    # Directivity angles (degrees)
    theta_angles: List[float] = field(default_factory=list)  # From inlet/exhaust axis
    phi_angles: List[float] = field(default_factory=list)  # Azimuthal

    # SPL at each angle
    spl_directivity: List[List[float]] = field(default_factory=list)  # dB

    # Peak noise direction
    peak_angle: float = 0.0  # degrees
    peak_spl: float = 0.0  # dB


@dataclass
class NoiseSource:
    """Individual noise source definition"""

    name: str
    source_type: NoiseSourceType

    # Source location
    location: Tuple[float, float, float] = (0, 0, 0)  # (x, y, z) in m

    # Source strength
    source_power: float = 0.0  # Watts
    reference_spl: float = 0.0  # dB at reference distance

    # Reference distance
    reference_distance: float = 1.0  # m

    # Frequency content
    dominant_frequency: float = 1000.0  # Hz
    bandwidth: float = 1000.0  # Hz

    # Directivity
    directivity: Optional[DirectivityPattern] = None

    # Operating condition
    operating_condition: str = "cruise"  # cruise, approach, takeoff, etc.


@dataclass
class AcousticResult:
    """Results of acoustic analysis"""

    # Noise sources
    noise_sources: List[NoiseSource] = field(default_factory=list)

    # Overall levels
    overall_spl: float = 0.0  # dB
    a_weighted: float = 0.0  # dBA

    # Per-source contributions
    source_contributions: Dict[str, float] = field(default_factory=dict)  # source_name -> dB

    # Frequency spectrum
    spectrum: SoundPressureLevel = field(default_factory=SoundPressureLevel)

    # Observer positions
    observer_levels: Dict[str, float] = field(default_factory=dict)  # observer_id -> dB

    # Time history (for flyover)
    time_history: List[float] = field(default_factory=list)  # SPL vs time
    time_steps: List[float] = field(default_factory=list)  # Time points

    # Certification metrics
    max_pnl: float = 0.0  # PNdB
    epnl: float = 0.0  # EPNdB
    sel: float = 0.0  # SEL (Sound Exposure Level)

    # Assessment
    certification_level: str = "Chapter_3"  # Chapter 3, Chapter 4, etc.
    margin: float = 0.0  # dB margin/limit


class AcousticsAnalyzer:
    """
    Performs acoustic analysis for aircraft.

    Key capabilities:
    1. Predict aerodynamic noise from CFD results
    2. Model propulsion noise sources
    3. Calculate sound pressure levels at observer locations
    4. Generate directivity patterns
    5. Compute community noise metrics
    6. Assess certification compliance
    """

    def __init__(self):
        self.noise_sources: List[NoiseSource] = []
        self.results: Dict[str, AcousticResult] = {}

        # Reference values
        self.p_ref = 20e-6  # Reference pressure (Pa)
        self.p_ref_2 = 1e-12  # Reference power (W)
        self.r_ref = 1.0  # Reference distance (m)

    def calculate_spl_from_power(
        self,
        power: float,
        distance: float,
        atmospheric_absorption: float = 0.0,
    ) -> float:
        """
        Calculate SPL from acoustic power.

        SPL = 10*log10(P/P_ref) - 20*log10(r/r_ref) - α*r

        Args:
            power: Acoustic power (W)
            distance: Distance from source (m)
            atmospheric_absorption: Absorption coefficient (dB/m)

        Returns:
            Sound pressure level (dB)
        """
        # Power contribution
        spl = 10 * math.log10(power / self.p_ref_2) if power > 0 else 0

        # Spherical spreading
        if distance > 0:
            spl -= 20 * math.log10(distance / self.r_ref)

        # Atmospheric absorption
        spl -= atmospheric_absorption * distance

        return spl

    def calculate_airframe_noise(
        self,
        velocity: float,
        air_density: float = 1.225,
        reference_area: float = 100.0,
    ) -> NoiseSource:
        """
        Calculate airframe noise using empirical methods.

        Based on Fink's method for airframe noise prediction.

        Args:
            velocity: Flight velocity (m/s)
            air_density: Air density (kg/m³)
            reference_area: Reference area (m²)

        Returns:
            NoiseSource with airframe noise characteristics
        """
        # Strouhal number peak
        st_peak = 0.2  # Typical for airframe noise

        # Characteristic length (wing thickness)
        delta = 0.1  # m

        # Peak frequency
        f_peak = st_peak * velocity / delta

        # Sound power (simplified)
        # W ~ ρ² * V⁸ * characteristic_area
        power = 1e-10 * air_density**2 * velocity**8 * reference_area / 1e8

        # Reference SPL at 1m
        spl_ref = self.calculate_spl_from_power(power, 1.0)

        source = NoiseSource(
            name="airframe_noise",
            source_type=NoiseSourceType.AIRFRAME,
            source_power=power,
            reference_spl=spl_ref,
            dominant_frequency=f_peak,
            bandwidth=f_peak * 2,
            operating_condition="cruise",
        )

        return source

    def calculate_landing_gear_noise(
        self,
        velocity: float,
        gear_config: str = "medium",
    ) -> NoiseSource:
        """
        Calculate landing gear noise.

        Based on empirical correlations for gear noise.

        Args:
            velocity: Approach velocity (m/s)
            gear_config: Gear size ("small", "medium", "large")

        Returns:
            NoiseSource for landing gear
        """
        # Configuration factors
        config_factors = {
            "small": 0.5,
            "medium": 1.0,
            "large": 2.0,
        }
        factor = config_factors.get(gear_config, 1.0)

        # Dominant frequency (strut vortex shedding)
        f_peak = 200 + 100 * factor  # Hz

        # Power (gear noise scales with V^6)
        power = 1e-8 * factor * (velocity / 70)**6

        spl_ref = self.calculate_spl_from_power(power, 1.0)

        return NoiseSource(
            name=f"landing_gear_{gear_config}",
            source_type=NoiseSourceType.LANDING_GEAR,
            source_power=power,
            reference_spl=spl_ref,
            dominant_frequency=f_peak,
            operating_condition="approach",
        )

    def calculate_jet_noise(
        self,
        jet_velocity: float,
        nozzle_diameter: float,
        temperature_ratio: float = 1.0,
    ) -> NoiseSource:
        """
        Calculate jet mixing noise.

        Based on Lighthill's acoustic analogy.

        Args:
            jet_velocity: Jet exit velocity (m/s)
            nozzle_diameter: Nozzle diameter (m)
            temperature_ratio: T_jet/T_ambient

        Returns:
            NoiseSource for jet noise
        """
        # Strouhal number for jet noise peak
        st_peak = 0.2

        # Peak frequency
        f_peak = st_peak * jet_velocity / nozzle_diameter

        # Acoustic efficiency (η ~ V^(-5) for cold jets)
        eta = 1e-4 * (jet_velocity / 300)**(-5)

        # Thrust power (simplified)
        thrust = jet_velocity**2 * nozzle_diameter**2  # Proportional
        power = eta * thrust * jet_velocity

        # Temperature correction
        power *= temperature_ratio**2

        spl_ref = self.calculate_spl_from_power(power, 1.0)

        return NoiseSource(
            name="jet_noise",
            source_type=NoiseSourceType.JET,
            source_power=power,
            reference_spl=spl_ref,
            dominant_frequency=f_peak,
            operating_condition="takeoff",
        )

    def calculate_propeller_noise(
        self,
        tip_speed: float,
        blade_count: int,
        power_input: float,
        blade_radius: float,
    ) -> NoiseSource:
        """
        Calculate propeller noise.

        Includes both thickness and loading noise.

        Args:
            tip_speed: Propeller tip speed (m/s)
            blade_count: Number of blades
            power_input: Engine power (W)
            blade_radius: Blade radius (m)

        Returns:
            NoiseSource for propeller noise
        """
        # Rotational frequency
        omega = tip_speed / blade_radius  # rad/s
        f_rot = omega / (2 * math.pi)  # Hz

        # Blade passing frequency
        f_bpf = blade_count * f_rot

        # Acoustic efficiency
        tip_mach = tip_speed / 343  # Mach number
        eta = 0.001 * tip_mach**3

        # Acoustic power
        power = eta * power_input

        spl_ref = self.calculate_spl_from_power(power, 1.0)

        return NoiseSource(
            name="propeller_noise",
            source_type=NoiseSourceType.PROPELLER,
            source_power=power,
            reference_spl=spl_ref,
            dominant_frequency=f_bpf,
            bandwidth=f_bpf,
            operating_condition="takeoff",
        )

    def calculate_observer_spl(
        self,
        source: NoiseSource,
        observer_position: Tuple[float, float, float],
        atmospheric_conditions: Optional[Dict[str, float]] = None,
    ) -> float:
        """
        Calculate SPL at observer location.

        Args:
            source: Noise source
            observer_position: Observer (x, y, z) position (m)
            atmospheric_conditions: Optional atmospheric data

        Returns:
            SPL at observer (dB)
        """
        # Calculate distance
        dx = observer_position[0] - source.location[0]
        dy = observer_position[1] - source.location[1]
        dz = observer_position[2] - source.location[2]
        distance = math.sqrt(dx**2 + dy**2 + dz**2)

        if distance < 0.1:
            distance = 0.1

        # Atmospheric absorption (simplified)
        alpha = 0.005  # dB/m at 1 kHz

        # Calculate SPL
        spl = self.calculate_spl_from_power(
            source.source_power,
            distance,
            alpha,
        )

        # Directivity correction (simplified)
        if source.directivity:
            theta = math.degrees(math.atan2(dy, distance))
            # Simple directivity model
            directivity_factor = 3 * math.cos(math.radians(theta))**2
            spl += directivity_factor

        return spl

    def calculate_flyover_noise(
        self,
        sources: List[NoiseSource],
        flight_path: List[Tuple[float, float, float, float]],  # (x, y, z, time)
        observer_position: Tuple[float, float, float],
    ) -> AcousticResult:
        """
        Calculate flyover noise time history.

        Args:
            sources: List of noise sources
            flight_path: Aircraft positions over time
            observer_position: Observer location

        Returns:
            AcousticResult with time history
        """
        result = AcousticResult()
        result.noise_sources = sources

        # Calculate SPL at each time step
        time_history = []
        time_points = []

        for i, (x, y, z, t) in enumerate(flight_path):
            total_spl = 0

            # Sum contributions from all sources
            for source in sources:
                # Update source location
                source.location = (x, y, z)

                # Calculate SPL
                spl = self.calculate_observer_spl(source, observer_position)

                # Logarithmic sum
                if i == 0:
                    total_spl = spl
                else:
                    total_spl = spl + 10 * math.log10(1 + 10**((total_spl - spl) / 10))

            time_history.append(total_spl)
            time_points.append(t)

        result.time_history = time_history
        result.time_steps = time_points

        # Calculate metrics
        if time_history:
            result.overall_spl = max(time_history)

            # SEL (Sound Exposure Level)
            # SEL = 10*log10(sum(10^(SPL/10)) * dt / t_ref)
            t_ref = 1.0
            if len(time_points) > 1:
                dt = time_points[1] - time_points[0]
                energy_sum = sum(10 ** (spl / 10) for spl in time_history)
                result.sel = 10 * math.log10(energy_sum * dt / t_ref)

        return result

    def calculate_a_weighted(self, spl: float, frequency: float) -> float:
        """
        Calculate A-weighted SPL.

        Args:
            spl: Unweighted SPL (dB)
            frequency: Center frequency (Hz)

        Returns:
            A-weighted SPL (dBA)
        """
        # A-weighting curve (simplified)
        def a_weighting(f):
            if f < 20:
                return -50
            elif f < 100:
                return -20 + 10 * math.log10(f / 100)
            elif f < 1000:
                return -5 + 2 * math.log10(f / 100)
            elif f < 5000:
                return 0
            else:
                return -5

        correction = a_weighting(frequency)
        return spl + correction

    def generate_directivity_pattern(
        self,
        source: NoiseSource,
        n_theta: int = 37,  # 5-degree increments
        n_phi: int = 1,
    ) -> DirectivityPattern:
        """
        Generate directivity pattern for noise source.

        Args:
            source: Noise source
            n_theta: Number of theta angles
            n_phi: Number of phi angles

        Returns:
            DirectivityPattern
        """
        pattern = DirectivityPattern()

        # Generate angles
        theta_angles = [i * 180 / (n_theta - 1) for i in range(n_theta)]
        pattern.theta_angles = theta_angles

        # Calculate SPL at each angle
        spl_directivity = []

        for theta in theta_angles:
            # Simple directivity model
            if source.source_type == NoiseSourceType.JET:
                # Jet noise: peak at ~30° from jet axis
                base = 5 * math.sin(math.radians(2 * theta))**2
            elif source.source_type == NoiseSourceType.PROPELLER:
                # Propeller: peak perpendicular to disk
                base = 10 * math.cos(math.radians(theta))**2
            else:
                # Dipole-like
                base = 3 * math.sin(math.radians(theta))**2

            spl_directivity.append([source.reference_spl + base])

        pattern.spl_directivity = spl_directivity
        pattern.peak_spl = max(max(row) for row in spl_directivity)
        pattern.peak_angle = theta_angles[spl_directivity.index(
            max(spl_directivity, key=lambda x: x[0])
        )]

        source.directivity = pattern
        return pattern

    def calculate_epnl(
        self,
        pnl_time_history: List[float],
        time_interval: float = 0.5,
    ) -> float:
        """
        Calculate Effective Perceived Noise Level (EPNL).

        EPNL = PNLTM + 10*log10(duration) + tone correction

        Args:
            pnl_time_history: PNL vs time
            time_interval: Time step (s)

        Returns:
            EPNdB
        """
        if not pnl_time_history:
            return 0.0

        # Maximum PNL
        pnl_max = max(pnl_time_history)

        # Duration correction
        # 10*log10(T/10) where T is 10dB-down duration
        threshold = pnl_max - 10
        duration = sum(1 for pnl in pnl_time_history if pnl > threshold) * time_interval

        duration_correction = 10 * math.log10(max(duration / 10, 0.1))

        # Tone correction (simplified - assume 3 dB)
        tone_correction = 3.0

        epnl = pnl_max + duration_correction + tone_correction

        return epnl

    def assess_certification(
        self,
        epnl_sideline: float,
        epnl_flyover: float,
        epnl_approach: float,
        aircraft_weight: float = 50000,  # kg
    ) -> Tuple[str, float]:
        """
        Assess noise certification compliance.

        ICAO Annex 16 Chapter 3/4 limits.

        Args:
            epnl_sideline: Sideline EPNdB
            epnl_flyover: Flyover EPNdB
            epnl_approach: Approach EPNdB
            aircraft_weight: Aircraft mass (kg)

        Returns:
            (certification_level, margin)
        """
        # Chapter 3 limits (simplified for subsonic jets)
        # Limits vary with aircraft weight

        # Weight factor
        if aircraft_weight < 35000:
            weight_factor = 0
        elif aircraft_weight < 85000:
            weight_factor = (aircraft_weight - 35000) / 50000 * 5
        else:
            weight_factor = 5

        # Chapter 3 limits
        limit_sideline = 103 + weight_factor
        limit_flyover = 98 + weight_factor
        limit_approach = 101 + weight_factor

        # Check compliance
        max_margin = min([
            limit_sideline - epnl_sideline,
            limit_flyover - epnl_flyover,
            limit_approach - epnl_approach,
        ])

        if max_margin >= 0:
            # Check for Chapter 4 (10 dB quieter)
            if max_margin >= 10:
                return "Chapter_4", max_margin
            else:
                return "Chapter_3", max_margin
        else:
            return "Non_Compliant", max_margin

    def export_vtk_acoustic(
        self,
        acoustic_result: AcousticResult,
        observer_positions: List[Tuple[float, float, float]],
        output_path: str,
    ) -> None:
        """
        Export acoustic results in VTK format.

        Args:
            acoustic_result: Acoustic analysis results
            observer_positions: List of observer positions
            output_path: Output VTK file path
        """
        with open(output_path, 'w') as f:
            # Write VTK header
            f.write("# vtk DataFile Version 3.0\n")
            f.write("ASCII\n")
            f.write("DATASET POLYDATA\n\n")

            # Write points
            f.write(f"POINTS {len(observer_positions)} float\n")
            for pos in observer_positions:
                f.write(f"{pos[0]} {pos[1]} {pos[2]}\n")

            # Write vertices
            f.write(f"\nVERTICES {len(observer_positions)} {len(observer_positions) * 2}\n")
            for i in range(len(observer_positions)):
                f.write(f"1 {i}\n")

            # Write point data
            f.write(f"\nPOINT_DATA {len(observer_positions)}\n")
            f.write("SCALARS SPL float 1\n")
            f.write("LOOKUP_TABLE default\n")

            # Write SPL values
            for i, pos in enumerate(observer_positions):
                observer_id = f"obs_{i}"
                spl = acoustic_result.observer_levels.get(observer_id, 0)
                f.write(f"{spl}\n")

        logger.info(f"Exported acoustic VTK to {output_path}")
