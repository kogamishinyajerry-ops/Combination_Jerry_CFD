"""
Base class for domain builders.

All domain builders inherit from BaseDomainBuilder and implement
the build() method according to their specific strategy.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Any

from ..schemas import (
    BoundaryCandidateType,
    DomainBuildMode,
    BoundaryCandidate,
    RegionMap,
)


@dataclass
class DomainBuilderContext:
    """
    Context provided to domain builders.

    Contains input shape, configuration, and optional
    healing report for additional context.
    """

    shape: Any  # OpenCASCADE TopoDS_Shape
    config: Any  # DomainBuilderConfig
    healing_report: Optional[Any] = None
    case_id: Optional[int] = None


@dataclass
class DomainBuilderResult:
    """
    Result from domain builder execution.

    Contains the extracted fluid domain shape,
    boundary candidates, and region map.
    """

    domain_shape: Any  # OpenCASCADE TopoDS_Shape
    boundary_candidates: list[BoundaryCandidate] = field(default_factory=list)
    region_map: RegionMap = field(default_factory=RegionMap)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseDomainBuilder(ABC):
    """
    Abstract base class for domain builders.

    Domain builders extract fluid domains from healed geometry
    according to specific strategies (external flow, internal flow, etc.).
    """

    # Builder metadata (set by subclasses)
    build_mode: DomainBuildMode = None
    name: str = "Base Domain Builder"
    description: str = "Base class for domain builders"
    supported_geometries: list[str] = ["STEP", "BREP"]

    @abstractmethod
    def build(self, context: DomainBuilderContext) -> DomainBuilderResult:
        """
        Build the fluid domain.

        Args:
            context: Builder context with shape and config

        Returns:
            DomainBuilderResult with domain shape and metadata

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        raise NotImplementedError("Subclasses must implement build()")

    def _validate_input(self, context: DomainBuilderContext) -> tuple[bool, Optional[str]]:
        """
        Validate input shape.

        Args:
            context: Builder context

        Returns:
            Tuple of (is_valid, error_message)
        """
        if context.shape is None:
            return False, "Input shape is None"

        # Additional validation can be added by subclasses
        return True, None

    def _create_boundary_candidate(
        self,
        candidate_id: str,
        candidate_type: BoundaryCandidateType,
        entity_refs: list[str],
        confidence: float,
        description: str,
        metrics: Optional[dict[str, Any]] = None,
    ) -> BoundaryCandidate:
        """
        Helper to create boundary candidates.

        Args:
            candidate_id: Unique identifier
            candidate_type: Type of boundary
            entity_refs: Source geometry entity references
            confidence: Confidence score (0-1)
            description: Human-readable description
            metrics: Optional metrics dict

        Returns:
            BoundaryCandidate instance
        """
        return BoundaryCandidate(
            candidate_id=candidate_id,
            candidate_type=candidate_type,
            source_entity_refs=entity_refs,
            confidence=confidence,
            description=description,
            metrics=metrics or {},
        )
