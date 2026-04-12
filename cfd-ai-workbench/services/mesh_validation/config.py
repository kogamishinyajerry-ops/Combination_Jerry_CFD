"""Configuration models for mesh validation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .schemas import MeshQualityThresholds


class MeshValidationConfig(BaseModel):
    """Configuration for the mesh validation service."""

    thresholds: MeshQualityThresholds = Field(
        default_factory=lambda: MeshQualityThresholds(
            max_non_orthogonality=70.0,
            max_aspect_ratio=1000.0,
            max_skewness=4.0,
        )
    )
    # Allow the service to run even if mesh_ok is False in checkMesh output
    allow_checkmesh_warning: bool = False
    # Require polyMesh directory to exist
    require_polymesh: bool = True
