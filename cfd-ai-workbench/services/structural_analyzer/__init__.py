"""
Structural Analysis Integration Module (Phase G.1)

Provides structural analysis capabilities for aircraft CAD geometries:
- FEM mesh generation from CAD surfaces
- Load case calculation from aerodynamic results
- Stress concentration detection
- Material property assignment
- Structural boundary conditions

This module integrates with the CAD semantic parser to understand
component structure and apply appropriate structural analysis.

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from .fem_mesh_generator import FEMMeshGenerator, MeshSettings, ElementType
from .load_calculator import LoadCalculator, LoadCase, AerodynamicLoads, LoadCaseType
from .stress_analyzer import (
    StressAnalyzer,
    StressResult,
    StressConcentration,
    FailureCriterion,
)
from .materials import MaterialDatabase, AircraftMaterial, MaterialProperties

__all__ = [
    # FEM Mesh Generation
    "FEMMeshGenerator",
    "MeshSettings",
    "ElementType",

    # Load Calculation
    "LoadCalculator",
    "LoadCase",
    "AerodynamicLoads",
    "LoadCaseType",

    # Stress Analysis
    "StressAnalyzer",
    "StressResult",
    "StressConcentration",
    "FailureCriterion",

    # Materials
    "MaterialDatabase",
    "AircraftMaterial",
    "MaterialProperties",
]
