"""Configuration models for numerics validation."""

from __future__ import annotations

from pydantic import BaseModel

from .schemas import NumericsQualityThresholds


class NumericsValidationConfig(BaseModel):
    """Configuration for the numerics validation service."""

    thresholds: NumericsQualityThresholds = NumericsQualityThresholds()
    # Allow solver to proceed even if not all fields fully converged
    allow_partial_convergence: bool = True
    # Allow solver to proceed even if divergence was detected but recovered
    allow_recovered_divergence: bool = False
