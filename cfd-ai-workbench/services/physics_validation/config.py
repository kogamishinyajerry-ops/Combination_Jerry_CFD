"""Physics validation configuration."""

from __future__ import annotations

from pydantic import BaseModel

from .schemas import PhysicsValidationThresholds


class PhysicsValidationConfig(BaseModel):
    """
    Configuration for physics validation checks.

    Allows partial override of default thresholds and toggling of
    optional check behavior.
    """
    thresholds: PhysicsValidationThresholds = PhysicsValidationThresholds()

    # If True, allow physically questionable results through with a warning
    # rather than blocking. Set to False for strict mode.
    allow_conditional_pass: bool = True

    # If True, allow force coefficient range violations to be treated as
    # warnings instead of failures (useful for novel configurations).
    allow_coefficient_warnings: bool = True
