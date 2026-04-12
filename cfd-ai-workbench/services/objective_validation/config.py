"""Configuration for objective validation service."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel

from .schemas import ObjectiveSpec, ObjectiveValidationThresholds


class ObjectiveValidationConfig(BaseModel):
    """
    Configuration for the objective validation service.

    Attributes:
        thresholds: Tunable quality thresholds for objective checks.
        objectives: Explicit list of ObjectiveSpec. If provided, overrides
            any objective spec found in the physics plan.
        allow_missing_spec: If True and no objective spec is provided or found
            in the physics plan, returns WARNING (advisory, can proceed).
            If False, returns FAILED with blocking failure when spec is absent.
        allow_partial_pass: If True, a mix of passed and failed objectives
            returns WARNING (can proceed with advisory). If False, any failure
            is blocking.
    """
    thresholds: ObjectiveValidationThresholds = ObjectiveValidationThresholds()
    objectives: Optional[List[ObjectiveSpec]] = None
    allow_missing_spec: bool = True  # missing spec = advisory warning, not blocking
    allow_partial_pass: bool = True  # partial pass = advisory warning, not blocking
