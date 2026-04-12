"""
Acoustic Propagation (Phase G.3)

Models sound propagation from source to receiver.

Features:
1. Atmospheric absorption
2. Ground reflection
3. Doppler effect
4. Atmospheric refraction
5. Spherical spreading

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .acoustics_analyzer import NoiseSource


@dataclass
class AtmosphericConditions:
    """Atmospheric conditions for propagation"""

    # Standard atmosphere
    temperature: float = 15.0  # °C
    pressure: float = 101325  # Pa
    humidity: float = 70  # % relative humidity

    # Altitude
    altitude: float = 0  # m

    # Wind
    wind_speed: float = 0  # m/s
    wind_direction: float = 0  # degrees (from north)

    def get_speed_of_sound(self) -> float:
        """Calculate speed of sound"""
        # c = sqrt(gamma * R * T)
        # c ≈ 331.3 * sqrt(1 + T/273.15)
        return 331.3 * math.sqrt(1 + self.temperature / 273.15)

    def get_air_density(self) -> float:
        """Calculate air density"""
        # ρ = P / (R * T)
        R = 287  # J/(kg·K)
        T = self.temperature + 273.15
        return self.pressure / (R * T)


@dataclass
class GroundSurface:
    """Ground surface properties"""

    impedance: float = 1.0  # Surface impedance ratio
    flow_resistivity: float = 200000  # Rayls/m (typical grass)
    type: str = "grass"  # grass, concrete, water, etc.

    # Reflection coefficient
    reflection_coefficient: float = 0.3  # 0-1


@dataclass
class PropagationPath:
    """Acoustic propagation path"""

    # Geometry
    source_position: Tuple[float, float, float] = (0, 0, 0)  # (x, y, z) m
    receiver_position: Tuple[float, float, float] = (0, 0, 0)  # (x, y, z) m
    slant_range: float = 100  # m (direct distance)

    # Path effects
    spreading_loss: float = 0  # dB
    atmospheric_absorption: float = 0  # dB
    ground_effect: float = 0  # dB
    refraction_loss: float = 0  # dB
    total_loss: float = 0  # dB

    # Direct ray
    direct_length: float = 100  # m
    direct_angle: float = 0  # degrees from horizontal

    # Reflected ray
    reflected_length: float = 0  # m
    reflection_angle: float = 0  # degrees (grazing angle)

    # Phase difference
    phase_difference: float = 0  # radians


class AcousticPropagation:
    """
    Models acoustic propagation from source to receiver.

    Key capabilities:
    1. Atmospheric absorption (ISO 9613-1)
    2. Ground reflection and absorption
    3. Spherical spreading
    4. Atmospheric refraction (temperature/wind gradients)
    5. Doppler effect for moving sources
    """

    def __init__(self):
        self.atmosphere = AtmosphericConditions()
        self.ground = GroundSurface()

    def calculate_geometric_spreading(
        self,
        distance: float,
        source_type: str = "point",
    ) -> float:
        """
        Calculate geometric spreading loss.

        Args:
            distance: Propagation distance (m)
            source_type: "point" or "line"

        Returns:
            Spreading loss (dB)
        """
        if distance < 0.1:
            return 0.0

        if source_type == "point":
            # Spherical spreading: 20*log10(r/r0)
            return 20 * math.log10(distance)
        else:  # line source
            # Cylindrical spreading: 10*log10(r/r0)
            return 10 * math.log10(distance)

    def calculate_atmospheric_absorption(
        self,
        distance: float,
        frequency: float = 1000,
        atmosphere: Optional[AtmosphericConditions] = None,
    ) -> float:
        """
        Calculate atmospheric absorption.

        Based on ISO 9613-1 standard.

        Args:
            distance: Propagation distance (m)
            frequency: Frequency (Hz)
            atmosphere: Atmospheric conditions

        Returns:
            Absorption loss (dB)
        """
        if distance <= 0:
            return 0.0

        atm = atmosphere or self.atmosphere

        # ISO 9613-1 simplified formula
        # α = 8.686 * f² * (1.84e-11 * (P/P0)^(-1) * (T/T0)^(1/2)
        #                 + (T/T0)^(-5/2) * 0.01278 * exp(-2239.1/T))

        T = atm.temperature + 273.15  # K
        P = atm.pressure / 101325  # Normalized pressure
        f = frequency / 1000  # kHz

        # Simplified absorption coefficient (dB/100m)
        if T > 0:
            alpha = 8.686 * f**2 * (
                1.84e-11 * P**(-1) * T**0.5
                + T**(-2.5) * 0.01278 * math.exp(-2239.1 / T)
                + 0.01278 * atm.humidity / 100 * math.exp(-6329 / T)
            ) * 100  # dB/100m
        else:
            alpha = 0.01  # Default

        return alpha * distance / 100

    def calculate_ground_effect(
        self,
        source_height: float,
        receiver_height: float,
        horizontal_range: float,
        frequency: float = 1000,
        ground: Optional[GroundSurface] = None,
    ) -> float:
        """
        Calculate ground reflection effect.

        Args:
            source_height: Source height above ground (m)
            receiver_height: Receiver height above ground (m)
            horizontal_range: Horizontal distance (m)
            frequency: Frequency (Hz)
            ground: Ground surface properties

        Returns:
            Ground effect correction (dB)
        """
        g = ground or self.ground

        # Direct distance
        r_direct = math.sqrt(
            horizontal_range**2 +
            (receiver_height - source_height)**2
        )

        # Reflected distance
        r_reflected = math.sqrt(
            horizontal_range**2 +
            (receiver_height + source_height)**2
        )

        # Grazing angle
        if r_reflected > 0:
            sin_psi = horizontal_range / r_reflected
        else:
            sin_psi = 0

        # Reflection coefficient (simplified)
        # For ground with flow resistivity
        if sin_psi > 0.01:
            R = 1 - 2 * g.flow_resistivity / (g.flow_resistivity + 500000)
        else:
            R = 1  # Specular reflection at grazing incidence

        # Phase difference
        wavelength = 340 / frequency if frequency > 0 else 1
        phase_diff = 2 * math.pi * (r_reflected - r_direct) / wavelength

        # Interference
        # Direct + reflected waves
        amplitude_direct = 1 / r_direct if r_direct > 0 else 1
        amplitude_reflected = R / r_reflected if r_reflected > 0 else 0

        # Coherent sum
        total = math.sqrt(
            amplitude_direct**2 +
            amplitude_reflected**2 +
            2 * amplitude_direct * amplitude_reflected * math.cos(phase_diff)
        )

        # Reference (no ground)
        reference = amplitude_direct

        # Ground effect in dB
        if reference > 0:
            ground_effect = 20 * math.log10(total / reference)
        else:
            ground_effect = 0

        # Limit for extreme cases
        return max(-20, min(6, ground_effect))

    def calculate_doppler_shift(
        self,
        source_velocity: float,
        receiver_velocity: float = 0,
        angle: float = 0,
        speed_of_sound: float = 340,
    ) -> float:
        """
        Calculate Doppler frequency shift.

        Args:
            source_velocity: Source velocity (m/s)
            receiver_velocity: Receiver velocity (m/s)
            angle: Angle between velocity and line of sight (degrees)
            speed_of_sound: Speed of sound (m/s)

        Returns:
            Frequency shift factor (f_observed / f_source)
        """
        v_s = source_velocity * math.cos(math.radians(angle))
        v_r = receiver_velocity

        if speed_of_sound > v_s:
            shift = (speed_of_sound + v_r) / (speed_of_sound - v_s)
        else:
            shift = 1.0  # Supersonic case (simplified)

        return shift

    def calculate_refraction_loss(
        self,
        source_height: float,
        receiver_height: float,
        range: float,
        temperature_gradient: float = 0,  # K/m
        wind_gradient: float = 0,  # 1/s
        speed_of_sound: float = 340,
    ) -> float:
        """
        Calculate atmospheric refraction loss.

        Args:
            source_height: Source height (m)
            receiver_height: Receiver height (m)
            range: Horizontal range (m)
            temperature_gradient: Temperature lapse rate (K/m)
            wind_gradient: Wind shear (1/s)
            speed_of_sound: Speed of sound (m/s)

        Returns:
            Refraction loss (dB)
        """
        # Effective sound speed gradient
        # dc/dz = dc/dT * dT/dz + dc/dw * dw/dz

        # Temperature effect
        c_gradient_T = 0.6  # (m/s)/K approximately
        dc_dz = c_gradient_T * temperature_gradient

        # Wind effect
        dc_dz += wind_gradient * speed_of_sound * 0.1

        # Radius of curvature
        # R = c0 / (dc/dz)
        if abs(dc_dz) > 0.001:
            radius = speed_of_sound / dc_dz
        else:
            radius = float('inf')

        # Refraction loss (simplified)
        # Shadow zone formation for downward refraction
        if dc_dz < -0.01:  # Downward refraction (temperature inversion)
            # Calculate shadow zone boundary
            shadow_boundary = math.sqrt(2 * source_height * abs(radius)) if radius != 0 else range

            if range > shadow_boundary:
                # In shadow zone
                excess = range - shadow_boundary
                loss = 0.2 * excess  # 0.2 dB per meter in shadow
                return min(loss, 25)  # Cap at 25 dB

        elif dc_dz > 0.01:  # Upward refraction (normal atmosphere)
            # Spherical wave shadowing
            loss = 0.01 * range  # 0.01 dB per 100m
            return min(loss, 5)  # Cap at 5 dB

        return 0

    def calculate_total_propagation_loss(
        self,
        source_position: Tuple[float, float, float],
        receiver_position: Tuple[float, float, float],
        frequency: float = 1000,
        source_type: str = "point",
    ) -> PropagationPath:
        """
        Calculate total propagation loss.

        Args:
            source_position: (x, y, z) source coordinates (m)
            receiver_position: (x, y, z) receiver coordinates (m)
            frequency: Frequency (Hz)
            source_type: Point or line source

        Returns:
            PropagationPath with all losses
        """
        path = PropagationPath()
        path.source_position = source_position
        path.receiver_position = receiver_position

        # Direct distance
        dx = receiver_position[0] - source_position[0]
        dy = receiver_position[1] - source_position[1]
        dz = receiver_position[2] - source_position[2]

        path.slant_range = math.sqrt(dx**2 + dy**2 + dz**2)
        path.direct_length = path.slant_range

        # Horizontal range
        horizontal_range = math.sqrt(dx**2 + dy**2)

        # Spreading loss
        path.spreading_loss = self.calculate_geometric_spreading(
            path.slant_range, source_type
        )

        # Atmospheric absorption
        path.atmospheric_absorption = self.calculate_atmospheric_absorption(
            path.slant_range, frequency, self.atmosphere
        )

        # Ground effect (if both near ground)
        source_height = source_position[2]
        receiver_height = receiver_position[2]

        if source_height < 100 and receiver_height < 100:
            path.ground_effect = self.calculate_ground_effect(
                source_height, receiver_height, horizontal_range, frequency
            )

        # Refraction loss
        path.refraction_loss = self.calculate_refraction_loss(
            source_height, receiver_height, horizontal_range
        )

        # Total loss
        path.total_loss = (
            path.spreading_loss +
            path.atmospheric_absorption +
            path.refraction_loss
        )
        # Ground effect can be negative (amplification)
        path.total_loss += path.ground_effect

        return path

    def propagate_spl(
        self,
        source_spl: float,
        source_position: Tuple[float, float, float],
        receiver_position: Tuple[float, float, float],
        frequency: float = 1000,
    ) -> float:
        """
        Propagate SPL from source to receiver.

        Args:
            source_spl: Source SPL at reference distance (dB)
            source_position: Source position (m)
            receiver_position: Receiver position (m)
            frequency: Frequency (Hz)

        Returns:
            SPL at receiver (dB)
        """
        path = self.calculate_total_propagation_loss(
            source_position, receiver_position, frequency
        )

        return source_spl - path.total_loss

    def calculate_noise_contour(
        self,
        source_position: Tuple[float, float, float],
        source_power: float,
        target_level: float,
        height: float = 1.2,  # Observer height (m)
        grid_resolution: float = 10,  # m
        max_distance: float = 1000,  # m
    ) -> List[Tuple[float, float]]:
        """
        Calculate noise contour (points where SPL = target_level).

        Args:
            source_position: Source position (m)
            source_power: Acoustic power (W)
            target_level: Target SPL (dB)
            height: Observer height (m)
            grid_resolution: Grid spacing (m)
            max_distance: Maximum search distance (m)

        Returns:
            List of (x, y) points on contour
        """
        contour = []

        # Calculate reference SPL at 1m
        ref_spl = 10 * math.log10(source_power / 1e-12) if source_power > 0 else 0

        # Search for contour
        for angle in range(0, 360, 5):
            # Binary search for distance
            r_min = 1
            r_max = max_distance

            for _ in range(20):
                r_mid = (r_min + r_max) / 2
                x = r_mid * math.cos(math.radians(angle))
                y = r_mid * math.sin(math.radians(angle))

                spl = self.propagate_spl(
                    ref_spl,
                    source_position,
                    (x, y, height),
                )

                if spl > target_level:
                    r_min = r_mid
                else:
                    r_max = r_mid

            # Add contour point
            x = r_min * math.cos(math.radians(angle))
            y = r_min * math.sin(math.radians(angle))
            contour.append((x, y))

        return contour
