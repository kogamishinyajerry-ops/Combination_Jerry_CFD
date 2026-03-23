"""Placeholder snappyHexMesh fallback builder for Step 4."""

from __future__ import annotations

from services.mesh_builder.schemas import MeshBuildMode
from .gmsh_builder import GmshBuilder
from .registry import register_mesh_builder


@register_mesh_builder
class SnappyBuilder(GmshBuilder):
    build_mode = MeshBuildMode.SNAPPY_FALLBACK
    name = "snappy_fallback"
    description = "Placeholder snappy fallback builder for local Step 4 wiring"
