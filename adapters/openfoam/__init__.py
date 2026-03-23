"""
OpenFOAM Adapter Package

Placeholder for OpenFOAM-related operations.
"""

from .mesh_convert import (
    OpenFOAMMeshConverter,
    convert_gmsh_to_openfoam,
)

__all__ = [
    'OpenFOAMMeshConverter',
    'convert_gmsh_to_openfoam',
]
