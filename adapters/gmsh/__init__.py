"""
Gmsh Adapter Package

Provides low-level Gmsh operations with error handling.
"""

from .mesh_ops import GmshMeshAdapter, initialize_gmsh
from .quality_ops import GmshQualityAdapter, compute_mesh_quality, check_mesh_quality
from .export_ops import GmshExportAdapter, export_mesh_msh

__all__ = [
    'GmshMeshAdapter',
    'initialize_gmsh',
    'GmshQualityAdapter',
    'compute_mesh_quality',
    'check_mesh_quality',
    'GmshExportAdapter',
    'export_mesh_msh',
]
