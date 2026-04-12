"""
CAD + Simulation Integrator Service

Combines CAD parsing with physics inference to automatically generate
OpenFOAM simulation configurations from STEP/IGES files.

Workflow:
1. CADSemanticParser: Parse STEP/IGES, extract topology and airfoil features
2. DomainExpert: Infer boundary conditions and recommend physics parameters
3. Output: Complete OpenFOAM configuration dictionaries

Usage:
    from services.cad_sim_integrator import CADSimIntegrator

    integrator = CADSimIntegrator()
    result = integrator.analyze(
        cad_file="wing.step",
        case_description="Transonic flight at Mach 0.85"
    )

    print(result.openfoam_config)
    print(result.boundary_conditions)
"""

from .integrator import CADSimIntegrator, IntegrationResult
from .reconfigurator import (
    AutoReconfigurator,
    BCUpdate,
    MeshUpdate,
    SimulationComparison,
    generate_snappy_mesh_dict,
)

__all__ = [
    "CADSimIntegrator",
    "IntegrationResult",
    "AutoReconfigurator",
    "BCUpdate",
    "MeshUpdate",
    "SimulationComparison",
    "generate_snappy_mesh_dict",
]
