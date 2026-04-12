"""
Base classes and shared primitives for all Core Spec objects.

Every Spec carries:
  - version:         Monotonically increasing integer for knowledge evolution
  - evidence_refs:   Links to EvidenceBundle items that justify this spec
  - correction_refs: Links to CorrectionSpec items that modified this spec
  - created_at / updated_at: Timestamp tracking
  - spec_id:         Unique identifier
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SpecStatus(str, Enum):
    """Lifecycle status of a spec object."""
    DRAFT = "draft"             # Initial creation, not yet reviewed
    CANDIDATE = "candidate"     # Proposed for promotion
    APPROVED = "approved"       # Engineer-approved standard
    DEPRECATED = "deprecated"   # Superseded by newer version
    REJECTED = "rejected"       # Explicitly rejected after review


class SpecScope(str, Enum):
    """Scope of applicability for a spec."""
    LOCAL = "local"             # Applies to a single case only
    FAMILY = "family"           # Applies to a family of similar cases
    GLOBAL = "global"           # Applies universally across all cases


class SpecBase(BaseModel):
    """
    Immutable base for all 7 core spec objects.

    Design principles:
    - Every field change increments `version`
    - Every change must reference evidence
    - Corrections are always traceable
    """

    spec_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique identifier for this spec instance",
    )
    version: int = Field(
        default=1,
        ge=1,
        description="Monotonically increasing version number",
    )
    status: SpecStatus = Field(
        default=SpecStatus.DRAFT,
        description="Current lifecycle status",
    )
    scope: SpecScope = Field(
        default=SpecScope.LOCAL,
        description="Scope of applicability",
    )

    # Traceability
    evidence_refs: list[str] = Field(
        default_factory=list,
        description="References to EvidenceBundle spec_ids",
    )
    correction_refs: list[str] = Field(
        default_factory=list,
        description="References to CorrectionSpec spec_ids that modified this spec",
    )

    # Metadata
    created_by: Optional[str] = Field(
        default=None,
        description="Engineer or system that created this spec",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Creation timestamp (UTC)",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Last modification timestamp (UTC)",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Free-form tags for categorization and search",
    )
    notes: Optional[str] = Field(
        default=None,
        description="Human-readable notes or rationale",
    )

    # Golden benchmark binding (Section 8.3 of requirements)
    benchmark_refs: list[str] = Field(
        default_factory=list,
        description="References to golden benchmark case IDs this spec is validated against",
    )

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
        }

    def bump_version(self, correction_ref: Optional[str] = None) -> None:
        """Increment version and optionally record correction reference."""
        self.version += 1
        self.updated_at = datetime.now(timezone.utc)
        if correction_ref:
            self.correction_refs.append(correction_ref)

    def bind_evidence(self, evidence_ref: str) -> None:
        """Link an evidence bundle to this spec."""
        if evidence_ref not in self.evidence_refs:
            self.evidence_refs.append(evidence_ref)

    def bind_benchmark(self, benchmark_id: str) -> None:
        """Bind this spec to a golden benchmark case."""
        if benchmark_id not in self.benchmark_refs:
            self.benchmark_refs.append(benchmark_id)
