"""
Thermal Analysis Module (Phase G.2)

Provides thermal analysis capabilities for aircraft components:
- Temperature field calculation from CFD results
- Heat transfer analysis (conduction, convection, radiation)
- Thermal stress calculation
- Material thermal property integration
- Thermal boundary conditions

This module integrates with CFD results to compute thermal loads
and evaluate thermal effects on aircraft structures.

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from .thermal_analyzer import (
    ThermalAnalyzer,
    ThermalResult,
    TemperatureField,
    HeatFlux,
    ThermalLoadCase,
    TransferMode,
)
from .thermal_stress import (
    ThermalStressCalculator,
    ThermalStressResult,
    ThermalCycleResult,
)
from .boundary_conditions import (
    ThermalBoundaryCondition,
    ConvectionBC,
    RadiationBC,
    FixedTempBC,
    BoundaryConditionManager,
    create_standard_aircraft_bcs,
)

__all__ = [
    # Thermal Analysis
    "ThermalAnalyzer",
    "ThermalResult",
    "TemperatureField",
    "HeatFlux",
    "ThermalLoadCase",
    "TransferMode",

    # Thermal Stress
    "ThermalStressCalculator",
    "ThermalStressResult",
    "ThermalCycleResult",

    # Boundary Conditions
    "ThermalBoundaryCondition",
    "ConvectionBC",
    "RadiationBC",
    "FixedTempBC",
    "BoundaryConditionManager",
    "create_standard_aircraft_bcs",
]
