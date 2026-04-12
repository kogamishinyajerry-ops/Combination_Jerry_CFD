"""Adapter contracts for the intervention layer."""

from __future__ import annotations

from abc import ABC, abstractmethod

from services.intervention.schemas import (
    InterventionArtifactBundle,
    InterventionContext,
    InterventionRequest,
)


class BaseInterventionAdapter(ABC):
    """Abstract adapter for advisory intervention analysis."""

    adapter_name = "base"

    @abstractmethod
    def build_artifacts(
        self,
        *,
        request: InterventionRequest,
        context: InterventionContext,
    ) -> InterventionArtifactBundle:
        """Build advisory intervention artifacts without mutating runtime assets."""
