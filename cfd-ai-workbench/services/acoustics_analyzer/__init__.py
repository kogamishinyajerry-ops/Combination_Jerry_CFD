"""
Acoustics Analysis Module (Phase G.3)

Provides acoustics prediction capabilities for aircraft:
- Aerodynamic noise prediction
- Propulsion noise modeling
- Sound propagation analysis
- Community noise assessment
- Acoustic signature calculation

This module integrates with CFD results to predict noise levels
and assess aircraft acoustic performance.

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from .acoustics_analyzer import (
    AcousticsAnalyzer,
    AcousticResult,
    NoiseSource,
    NoiseSourceType,
    SoundPressureLevel,
    DirectivityPattern,
)
from .noise_models import (
    AirframeNoiseModel,
    JetNoiseModel,
    PropellerNoiseModel,
)
from .propagation import AcousticPropagation, AtmosphericConditions

__all__ = [
    # Acoustics Analysis
    "AcousticsAnalyzer",
    "AcousticResult",
    "NoiseSource",
    "NoiseSourceType",
    "SoundPressureLevel",
    "DirectivityPattern",

    # Noise Models
    "AirframeNoiseModel",
    "JetNoiseModel",
    "PropellerNoiseModel",

    # Propagation
    "AcousticPropagation",
    "AtmosphericConditions",
]
