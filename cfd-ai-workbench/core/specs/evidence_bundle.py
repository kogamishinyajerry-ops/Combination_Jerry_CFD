"""
EvidenceBundle — Evidence package object.

Captures structured evidence that backs any decision, knowledge claim,
or correction in the system. Every Gate check, every explanation, and
every correction must be traceable to evidence.

Used by:
  - Governance (all phases): Gate evidence verification
  - CorrectionSpec: Evidence for what was wrong and what is correct
  - ReportSpec: Evidence behind each chart/explanation
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class EvidenceType(str, Enum):
    """Type of evidence item."""
    CHART = "chart"                    # A generated chart/plot
    TABLE = "table"                    # A data table
    METRIC = "metric"                  # A numeric metric value
    LOG_EXCERPT = "log_excerpt"        # Excerpt from solver/system log
    COMPARISON = "comparison"          # Case-to-case comparison data
    SCREENSHOT = "screenshot"          # Visual screenshot
    RESIDUAL_DATA = "residual_data"    # Convergence residual trace
    BENCHMARK_RESULT = "benchmark_result"  # Golden benchmark comparison
    ENGINEER_STATEMENT = "engineer_statement"  # Engineer's written rationale
    LITERATURE_REF = "literature_ref"  # Reference to published literature
    FIELD_DATA = "field_data"          # Extracted field data (velocity, pressure, etc.)
    CONFIGURATION = "configuration"    # Configuration snapshot


class EvidenceSource(str, Enum):
    """Where the evidence originated."""
    SYSTEM_GENERATED = "system_generated"  # Automatically produced by the system
    ENGINEER_PROVIDED = "engineer_provided"  # Manually provided by engineer
    BENCHMARK = "benchmark"              # From golden benchmark set
    LITERATURE = "literature"            # From published literature
    CORRECTION = "correction"            # From a correction process
    REPLAY = "replay"                    # From a replay verification


class EvidenceItem(BaseModel):
    """A single piece of evidence within a bundle."""

    item_id: str = Field(description="Unique item identifier within bundle")
    evidence_type: EvidenceType = Field(description="Type of evidence")
    source: EvidenceSource = Field(
        default=EvidenceSource.SYSTEM_GENERATED,
        description="Where this evidence came from",
    )
    description: str = Field(description="Human-readable description")

    # Content
    value: Optional[Any] = Field(
        default=None,
        description="Numeric or structured value",
    )
    artifact_path: Optional[str] = Field(
        default=None,
        description="Path to artifact file (chart, table, screenshot)",
    )
    text_content: Optional[str] = Field(
        default=None,
        description="Text content (log excerpt, statement, etc.)",
    )
    data: Optional[dict] = Field(
        default=None,
        description="Structured data payload",
    )

    # Context
    case_id: Optional[str] = Field(
        default=None,
        description="Case this evidence relates to",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Session this evidence was collected from",
    )
    timestamp: Optional[str] = Field(
        default=None,
        description="When this evidence was collected (ISO 8601)",
    )

    # Quality
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence level in this evidence (0.0–1.0)",
    )
    verified: bool = Field(
        default=False,
        description="Whether this evidence has been engineer-verified",
    )


class EvidenceBundle(SpecBase):
    """
    A collection of evidence items that together justify a decision,
    knowledge claim, or correction.

    Design principle: No gate can pass, no correction can be applied,
    and no explanation can be published without an associated EvidenceBundle.
    """

    # Identity
    bundle_name: str = Field(
        description="Human-readable name for this evidence bundle",
    )
    description: str = Field(
        default="",
        description="What decision or claim this evidence supports",
    )

    # Context
    related_spec_type: Optional[str] = Field(
        default=None,
        description="Type of spec this evidence supports (TaskSpec, ComponentSpec, etc.)",
    )
    related_spec_id: Optional[str] = Field(
        default=None,
        description="ID of the spec this evidence supports",
    )
    gate_id: Optional[str] = Field(
        default=None,
        description="Gate ID this evidence was collected for",
    )

    # Evidence items
    items: list[EvidenceItem] = Field(
        default_factory=list,
        description="Collection of evidence items",
    )

    def add_item(self, item: EvidenceItem) -> None:
        """Add an evidence item to the bundle."""
        self.items.append(item)

    def get_items_by_type(self, evidence_type: EvidenceType) -> list[EvidenceItem]:
        """Get all items of a specific type."""
        return [i for i in self.items if i.evidence_type == evidence_type]

    @property
    def all_verified(self) -> bool:
        """Check if all evidence items have been verified."""
        return all(i.verified for i in self.items) if self.items else False

    @property
    def min_confidence(self) -> float:
        """Minimum confidence across all items."""
        if not self.items:
            return 0.0
        return min(i.confidence for i in self.items)

    @property
    def has_engineer_evidence(self) -> bool:
        """Check if bundle includes any engineer-provided evidence."""
        return any(
            i.source == EvidenceSource.ENGINEER_PROVIDED
            for i in self.items
        )
