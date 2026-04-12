"""
Noise Models (Phase G.3)

Specialized noise prediction models for different aircraft noise sources.

Features:
1. Airframe noise (flaps, slats, landing gear)
2. Jet noise (mixing, shock)
3. Propeller/fan noise
4. Core engine noise
5. Boundary layer noise

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .acoustics_analyzer import NoiseSource, NoiseSourceType


@dataclass
class AirframeNoiseResult:
    """Results from airframe noise calculation"""

    # Component contributions
    wing_noise: float = 0.0  # dB
    flap_noise: float = 0.0  # dB
    slat_noise: float = 0.0  # dB
    gear_noise: float = 0.0  # dB

    # Total
    total_airframe_noise: float = 0.0  # dB

    # Frequency content
    peak_frequency: float = 500.0  # Hz


@dataclass
class JetNoiseResult:
    """Results from jet noise calculation"""

    # Noise components
    mixing_noise: float = 0.0  # dB
    shock_noise: float = 0.0  # dB
    total_jet_noise: float = 0.0  # dB

    # Directivity
    peak_angle: float = 30.0  # degrees from jet axis
    peak_spl: float = 0.0  # dB

    # Frequency
    peak_frequency: float = 500.0  # Hz


@dataclass
class PropellerNoiseResult:
    """Results from propeller noise calculation"""

    # Noise components
    thickness_noise: float = 0.0  # dB (loading noise)
    loading_noise: float = 0.0  # dB (thickness noise)
    vortex_noise: float = 0.0  # dB
    total_noise: float = 0.0  # dB

    # Harmonics
    bpf_harmonics: List[float] = field(default_factory=list)  # dB at each harmonic

    # Frequency
    blade_passing_frequency: float = 100.0  # Hz


class AirframeNoiseModel:
    """
    Airframe noise prediction model.

    Based on Fink's method and NASA ANOPP.
    """

    def __init__(self):
        self.reference_velocity = 100.0  # m/s
        self.reference_length = 0.1  # m

    def calculate_wing_noise(
        self,
        velocity: float,
        span: float,
        chord: float,
        angle_of_attack: float = 0.0,
    ) -> NoiseSource:
        """
        Calculate wing trailing edge noise.

        Args:
            velocity: Flight velocity (m/s)
            span: Wing span (m)
            chord: Mean chord (m)
            angle_of_attack: Angle of attack (degrees)

        Returns:
            NoiseSource for wing noise
        """
        # Strouhal number
        st = 0.1

        # Peak frequency
        f_peak = st * velocity / chord

        # Noise level (simplified)
        # L ~ log(V^5 * S * characteristic_length)
        base_level = 60 + 40 * math.log10(velocity / 100)
        area_factor = 10 * math.log10(span * chord / 10)

        # Angle of attack correction
        aoa_correction = 0.5 * abs(angle_of_attack)

        spl = base_level + area_factor + aoa_correction

        # Convert to power
        power = 10 ** ((spl - 10 * math.log10(1)) / 10) * 1e-12

        return NoiseSource(
            name="wing_noise",
            source_type=NoiseSourceType.AIRFRAME,
            source_power=power,
            reference_spl=spl,
            dominant_frequency=f_peak,
        )

    def calculate_flap_noise(
        self,
        velocity: float,
        flap_span: float,
        flap_chord: float,
        flap_deflection: float = 30.0,
    ) -> NoiseSource:
        """
        Calculate flap side-edge noise.

        Args:
            velocity: Flight velocity (m/s)
            flap_span: Flap span (m)
            flap_chord: Flap chord (m)
            flap_deflection: Flap deflection (degrees)

        Returns:
            NoiseSource for flap noise
        """
        # Peak frequency
        f_peak = 300 + 5 * flap_deflection  # Hz

        # Noise level
        base_level = 70 + 40 * math.log10(velocity / 100)
        deflection_correction = 10 * math.log10(1 + flap_deflection / 30)

        spl = base_level + deflection_correction
        power = 10 ** ((spl) / 10) * 1e-12

        return NoiseSource(
            name="flap_noise",
            source_type=NoiseSourceType.HIGH_LIFT,
            source_power=power,
            reference_spl=spl,
            dominant_frequency=f_peak,
        )

    def calculate_slat_noise(
        self,
        velocity: float,
        slat_chord: float,
        slat_gap: float = 0.02,
    ) -> NoiseSource:
        """
        Calculate slat noise.

        Args:
            velocity: Flight velocity (m/s)
            slat_chord: Slat chord (m)
            slat_gap: Slat gap (m)

        Returns:
            NoiseSource for slat noise
        """
        # Peak frequency (gap resonance)
        f_peak = velocity / (2 * slat_gap)

        # Noise level
        base_level = 65 + 40 * math.log10(velocity / 100)
        gap_correction = 5 * math.log10(slat_gap / 0.02)

        spl = base_level + gap_correction
        power = 10 ** ((spl) / 10) * 1e-12

        return NoiseSource(
            name="slat_noise",
            source_type=NoiseSourceType.HIGH_LIFT,
            source_power=power,
            reference_spl=spl,
            dominant_frequency=f_peak,
        )

    def calculate_total_airframe_noise(
        self,
        velocity: float,
        wing_span: float,
        wing_chord: float,
        flap_span: float = 10.0,
        flap_deflection: float = 0.0,
        slat_gap: float = 0.0,
    ) -> AirframeNoiseResult:
        """
        Calculate total airframe noise.

        Args:
            velocity: Flight velocity (m/s)
            wing_span: Wing span (m)
            wing_chord: Wing chord (m)
            flap_span: Flap span (m)
            flap_deflection: Flap deflection (degrees)
            slat_gap: Slat gap (m)

        Returns:
            AirframeNoiseResult
        """
        result = AirframeNoiseResult()

        # Calculate components
        wing = self.calculate_wing_noise(velocity, wing_span, wing_chord)
        result.wing_noise = wing.reference_spl

        total_db = wing.reference_spl

        if flap_deflection > 0:
            flap = self.calculate_flap_noise(velocity, flap_span, wing_chord * 0.3, flap_deflection)
            result.flap_noise = flap.reference_spl
            total_db = self._add_db(total_db, flap.reference_spl)

        if slat_gap > 0:
            slat = self.calculate_slat_noise(velocity, wing_chord * 0.15, slat_gap)
            result.slat_noise = slat.reference_spl
            total_db = self._add_db(total_db, slat.reference_spl)

        result.total_airframe_noise = total_db
        result.peak_frequency = wing.dominant_frequency

        return result

    @staticmethod
    def _add_db(db1: float, db2: float) -> float:
        """Add two dB levels logarithmically"""
        if db1 < db2:
            db1, db2 = db2, db1
        return db1 + 10 * math.log10(1 + 10**((db2 - db1) / 10))


class JetNoiseModel:
    """
    Jet noise prediction model.

    Based on Lighthill's acoustic analogy and NASA methods.
    """

    def __init__(self):
        self.gamma = 1.4  # Specific heat ratio
        self.r_gas = 287  # J/(kg·K)

    def calculate_mixing_noise(
        self,
        jet_velocity: float,
        ambient_velocity: float = 0.0,
        nozzle_diameter: float = 0.5,
        temperature_ratio: float = 1.0,
        density_ratio: float = 1.0,
    ) -> NoiseSource:
        """
        Calculate jet mixing noise.

        Args:
            jet_velocity: Jet exit velocity (m/s)
            ambient_velocity: Ambient/flight velocity (m/s)
            nozzle_diameter: Nozzle diameter (m)
            temperature_ratio: T_jet / T_ambient
            density_ratio: rho_jet / rho_ambient

        Returns:
            NoiseSource for jet mixing noise
        """
        # Relative velocity
        v_rel = jet_velocity - ambient_velocity

        # Strouhal number at peak
        st_peak = 0.2

        # Peak frequency
        f_peak = st_peak * v_rel / nozzle_diameter

        # Acoustic efficiency
        # eta ~ (V_rel / c0)^5 * some function of temperature/density
        mach_jet = jet_velocity / 340

        eta = 1e-4 * mach_jet**5
        eta *= temperature_ratio**2
        eta *= density_ratio**0.5

        # Acoustic power
        # W = eta * thrust_power
        mass_flow = 100 * density_ratio  # kg/s (simplified)
        thrust = mass_flow * v_rel
        power = eta * thrust * jet_velocity

        # Reference SPL
        spl_ref = 10 * math.log10(power / 1e-12) if power > 0 else 0

        return NoiseSource(
            name="jet_mixing_noise",
            source_type=NoiseSourceType.JET,
            source_power=power,
            reference_spl=spl_ref,
            dominant_frequency=f_peak,
        )

    def calculate_shock_noise(
        self,
        jet_velocity: float,
        nozzle_diameter: float = 0.5,
        temperature_ratio: float = 1.0,
        mach_number: float = 1.0,
    ) -> Optional[NoiseSource]:
        """
        Calculate shock-associated noise (for supersonic jets).

        Args:
            jet_velocity: Jet velocity (m/s)
            nozzle_diameter: Nozzle diameter (m)
            temperature_ratio: T_jet / T_ambient
            mach_number: Nozzle exit Mach number

        Returns:
            NoiseSource for shock noise, or None if subsonic
        """
        if mach_number < 1.0:
            return None

        # Shock cell spacing
        # L_s = D * 1.5 * sqrt(Mj^2 - 1)
        shock_spacing = nozzle_diameter * 1.5 * math.sqrt(mach_number**2 - 1)

        # Peak frequency (broadband shock noise)
        f_peak = jet_velocity / (2 * shock_spacing)

        # Shock noise level (simplified)
        # Dominant at certain angles relative to jet axis
        excess_mach = mach_number - 1.0
        spl_shock = 80 + 20 * math.log10(excess_mach + 0.1)

        power = 10 ** ((spl_shock) / 10) * 1e-12

        return NoiseSource(
            name="jet_shock_noise",
            source_type=NoiseSourceType.JET,
            source_power=power,
            reference_spl=spl_shock,
            dominant_frequency=f_peak,
        )

    def calculate_total_jet_noise(
        self,
        jet_velocity: float,
        nozzle_diameter: float = 0.5,
        temperature_ratio: float = 1.0,
        mach_number: float = 0.9,
    ) -> JetNoiseResult:
        """
        Calculate total jet noise.

        Args:
            jet_velocity: Jet velocity (m/s)
            nozzle_diameter: Nozzle diameter (m)
            temperature_ratio: T_jet / T_ambient
            mach_number: Exit Mach number

        Returns:
            JetNoiseResult
        """
        result = JetNoiseResult()

        # Mixing noise
        mixing = self.calculate_mixing_noise(
            jet_velocity, 0, nozzle_diameter, temperature_ratio
        )
        result.mixing_noise = mixing.reference_spl
        total_db = mixing.reference_spl
        result.peak_frequency = mixing.dominant_frequency

        # Shock noise (if supersonic)
        shock = self.calculate_shock_noise(
            jet_velocity, nozzle_diameter, temperature_ratio, mach_number
        )
        if shock:
            result.shock_noise = shock.reference_spl
            total_db = AirframeNoiseModel._add_db(total_db, shock.reference_spl)

        result.total_jet_noise = total_db
        result.peak_angle = 30.0  # degrees from jet axis
        result.peak_spl = total_db + 3  # Directivity peak

        return result


class PropellerNoiseModel:
    """
    Propeller noise prediction model.

    Based on Gutin's theory and Farassat's formulations.
    """

    def __init__(self):
        self.c0 = 340  # Speed of sound (m/s)

    def calculate_thickness_noise(
        self,
        tip_speed: float,
        blade_count: int,
        blade_area: float,
        observer_distance: float = 1.0,
    ) -> NoiseSource:
        """
        Calculate thickness noise (monopole).

        Args:
            tip_speed: Blade tip speed (m/s)
            blade_count: Number of blades
            blade_area: Total blade area (m²)
            observer_distance: Observer distance (m)

        Returns:
            NoiseSource for thickness noise
        """
        # Rotational frequency
        # Assuming blade radius of 2m
        radius = 2.0
        omega = tip_speed / radius
        f_rot = omega / (2 * math.pi)

        # Blade passing frequency
        f_bpf = blade_count * f_rot

        # Thickness noise (Gutin)
        tip_mach = tip_speed / self.c0

        # Simplified Gutin formula
        thickness_spl = 70 + 60 * math.log10(tip_mach) if tip_mach > 0 else 70
        thickness_spl += 10 * math.log10(blade_count)
        thickness_spl += 10 * math.log10(blade_area)

        power = 10 ** ((thickness_spl) / 10) * 1e-12

        return NoiseSource(
            name="propeller_thickness_noise",
            source_type=NoiseSourceType.PROPELLER,
            source_power=power,
            reference_spl=thickness_spl,
            dominant_frequency=f_bpf,
        )

    def calculate_loading_noise(
        self,
        thrust: float,
        tip_speed: float,
        blade_count: int,
        blade_radius: float = 2.0,
    ) -> NoiseSource:
        """
        Calculate loading noise (dipole).

        Args:
            thrust: Propeller thrust (N)
            tip_speed: Blade tip speed (m/s)
            blade_count: Number of blades
            blade_radius: Blade radius (m)

        Returns:
            NoiseSource for loading noise
        """
        # Rotational frequency
        omega = tip_speed / blade_radius
        f_rot = omega / (2 * math.pi)
        f_bpf = blade_count * f_rot

        # Loading noise
        tip_mach = tip_speed / self.c0

        loading_spl = 60 + 50 * math.log10(tip_mach) if tip_mach > 0 else 60
        loading_spl += 10 * math.log10(thrust / 1000) if thrust > 0 else 0
        loading_spl += 5 * math.log10(blade_count)

        power = 10 ** ((loading_spl) / 10) * 1e-12

        return NoiseSource(
            name="propeller_loading_noise",
            source_type=NoiseSourceType.PROPELLER,
            source_power=power,
            reference_spl=loading_spl,
            dominant_frequency=f_bpf * 2,  # Loading peaks at 2xBPF
        )

    def calculate_total_propeller_noise(
        self,
        thrust: float,
        tip_speed: float,
        blade_count: int,
        blade_radius: float = 2.0,
        blade_area: float = 5.0,
    ) -> PropellerNoiseResult:
        """
        Calculate total propeller noise.

        Args:
            thrust: Propeller thrust (N)
            tip_speed: Blade tip speed (m/s)
            blade_count: Number of blades
            blade_radius: Blade radius (m)
            blade_area: Total blade area (m²)

        Returns:
            PropellerNoiseResult
        """
        result = PropellerNoiseResult()

        # Calculate components
        thickness = self.calculate_thickness_noise(
            tip_speed, blade_count, blade_area
        )
        result.thickness_noise = thickness.reference_spl

        loading = self.calculate_loading_noise(
            thrust, tip_speed, blade_count, blade_radius
        )
        result.loading_noise = loading.reference_spl

        # Vortex noise (broadband)
        vortex_spl = thickness.reference_spl - 10
        result.vortex_noise = vortex_spl

        # Total
        result.blade_passing_frequency = loading.dominant_frequency

        # Logarithmic sum
        total = AirframeNoiseModel._add_db(
            result.thickness_noise,
            result.loading_noise
        )
        total = AirframeNoiseModel._add_db(total, result.vortex_noise)
        result.total_noise = total

        # Harmonics
        for n in range(1, 6):
            harmonic_level = total - 5 * n  # Decreasing with harmonic number
            result.bpf_harmonics.append(harmonic_level)

        return result
