"""
Report Draft Schemas — Data models for the Report Teach loop.

A ReportDraft is NOT a canonical spec — it is a working artifact.
Only after engineer approval do corrections flow into ReportSpec updates.

Design:
  - ReportDraft is assembled from ExecutionResult + ReportSpec
  - DraftSection maps 1:1 to ReportSpec section definitions
  - DraftChart/DraftTable carry rendered artifacts + explanation drafts
  - Status lifecycle: ASSEMBLED → UNDER_REVIEW → CORRECTED → APPROVED
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class DraftStatus(str, Enum):
    """Lifecycle status of a report draft."""
    ASSEMBLED = "assembled"        # Fresh from assembler, ready for review
    UNDER_REVIEW = "under_review"  # Engineer is actively reviewing
    CORRECTED = "corrected"        # Engineer has made corrections
    APPROVED = "approved"          # Engineer has approved this draft


class DraftChart(BaseModel):
    """A rendered chart within a draft section."""

    chart_id: str = Field(description="Unique chart identifier (matches ReportSpec ChartRequirement)")
    chart_type: str = Field(description="Chart type (line, bar, contour, etc.)")
    title: str = Field(description="Chart title")

    # Rendered output
    artifact_path: Optional[str] = Field(
        default=None,
        description="Path to rendered chart image/file",
    )
    rendered: bool = Field(
        default=False,
        description="Whether this chart has been successfully rendered",
    )

    # Data binding
    source_step_id: Optional[str] = Field(
        default=None,
        description="ActionStep ID that produced this chart",
    )
    data_snapshot: Optional[dict[str, Any]] = Field(
        default=None,
        description="Snapshot of the data used to create this chart",
    )

    # Explanation
    explanation_text: str = Field(
        default="",
        description="Auto-generated explanation draft for this chart",
    )
    explanation_evidence_refs: list[str] = Field(
        default_factory=list,
        description="Evidence item IDs backing the explanation",
    )

    # Presentation
    order: int = Field(default=0, description="Display order within section")
    required: bool = Field(default=True, description="Whether this chart was required by ReportSpec")


class DraftTable(BaseModel):
    """A rendered table within a draft section."""

    table_id: str = Field(description="Unique table identifier (matches ReportSpec TableRequirement)")
    title: str = Field(description="Table title")

    # Rendered output
    data: Optional[dict[str, Any]] = Field(
        default=None,
        description="Table data (columns/rows)",
    )
    artifact_path: Optional[str] = Field(
        default=None,
        description="Path to exported table file (CSV/HTML)",
    )
    rendered: bool = Field(
        default=False,
        description="Whether this table has been successfully rendered",
    )

    # Data binding
    source_step_id: Optional[str] = Field(
        default=None,
        description="ActionStep ID that produced this table",
    )

    # Explanation
    explanation_text: str = Field(
        default="",
        description="Auto-generated explanation draft for this table",
    )
    explanation_evidence_refs: list[str] = Field(
        default_factory=list,
        description="Evidence item IDs backing the explanation",
    )

    # Presentation
    order: int = Field(default=0, description="Display order within section")
    required: bool = Field(default=True, description="Whether this table was required by ReportSpec")


class DraftSection(BaseModel):
    """A section within a report draft, mapping to ReportSpec.ReportSection."""

    section_id: str = Field(description="Section identifier (matches ReportSpec)")
    section_type: str = Field(description="Section type from ReportSectionType")
    title: str = Field(description="Section title")
    order: int = Field(description="Display order (1-based)")

    # Content
    charts: list[DraftChart] = Field(
        default_factory=list,
        description="Charts in this section",
    )
    tables: list[DraftTable] = Field(
        default_factory=list,
        description="Tables in this section",
    )
    explanation_text: str = Field(
        default="",
        description="Section-level explanation text",
    )

    # Evidence
    evidence_bundle_id: Optional[str] = Field(
        default=None,
        description="EvidenceBundle ID for this section",
    )

    # Status
    complete: bool = Field(
        default=False,
        description="Whether all required charts/tables are present",
    )

    @property
    def charts_rendered_count(self) -> int:
        """Count of successfully rendered charts."""
        return sum(1 for c in self.charts if c.rendered)

    @property
    def charts_required_count(self) -> int:
        """Count of required charts."""
        return sum(1 for c in self.charts if c.required)

    @property
    def tables_rendered_count(self) -> int:
        """Count of successfully rendered tables."""
        return sum(1 for t in self.tables if t.rendered)

    @property
    def tables_required_count(self) -> int:
        """Count of required tables."""
        return sum(1 for t in self.tables if t.required)

    @property
    def all_required_rendered(self) -> bool:
        """Check if all required charts and tables are rendered."""
        charts_ok = all(c.rendered for c in self.charts if c.required)
        tables_ok = all(t.rendered for t in self.tables if t.required)
        return charts_ok and tables_ok


class ReportDraft(BaseModel):
    """
    Working report draft — the central object in the Teach Loop.

    Assembled from ExecutionResult + ReportSpec, this object flows through:
      1. Assembly (auto-generated)
      2. Gate checks (G2-P1, G3-P1)
      3. Engineer review & correction
      4. Correction capture → CorrectionSpec(s)
      5. Approval (or iteration)
    """

    draft_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique draft identifier",
    )
    report_spec_id: str = Field(
        description="ReportSpec ID this draft was assembled from",
    )
    case_id: Optional[str] = Field(
        default=None,
        description="Case this draft belongs to",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Session this draft was generated from",
    )

    # Content
    title: str = Field(
        default="CFD Analysis Report",
        description="Report title (from ReportSpec template)",
    )
    sections: list[DraftSection] = Field(
        default_factory=list,
        description="Ordered list of draft sections",
    )

    # Evidence
    evidence_bundle_id: Optional[str] = Field(
        default=None,
        description="Top-level EvidenceBundle ID for the entire draft",
    )

    # Lifecycle
    status: DraftStatus = Field(
        default=DraftStatus.ASSEMBLED,
        description="Current lifecycle status",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    reviewed_by: Optional[str] = Field(
        default=None,
        description="Engineer who reviewed/corrected this draft",
    )

    # Metrics
    version: int = Field(
        default=1,
        description="Draft version (incremented on each correction cycle)",
    )

    @property
    def total_charts(self) -> int:
        """Total charts across all sections."""
        return sum(len(s.charts) for s in self.sections)

    @property
    def total_charts_rendered(self) -> int:
        """Total rendered charts across all sections."""
        return sum(s.charts_rendered_count for s in self.sections)

    @property
    def total_required_charts(self) -> int:
        """Total required charts across all sections."""
        return sum(s.charts_required_count for s in self.sections)

    @property
    def total_tables(self) -> int:
        """Total tables across all sections."""
        return sum(len(s.tables) for s in self.sections)

    @property
    def total_tables_rendered(self) -> int:
        """Total rendered tables across all sections."""
        return sum(s.tables_rendered_count for s in self.sections)

    @property
    def total_required_tables(self) -> int:
        """Total required tables across all sections."""
        return sum(s.tables_required_count for s in self.sections)

    @property
    def chart_completeness_ratio(self) -> float:
        """Ratio of rendered required charts to total required charts."""
        total = self.total_required_charts
        if total == 0:
            return 1.0
        return self.total_charts_rendered / total

    @property
    def table_completeness_ratio(self) -> float:
        """Ratio of rendered required tables to total required tables."""
        total = self.total_required_tables
        if total == 0:
            return 1.0
        return self.total_tables_rendered / total

    @property
    def all_explanations_have_evidence(self) -> bool:
        """Check if every explanation has at least one evidence reference."""
        for section in self.sections:
            # Check section-level explanation
            if section.explanation_text and not section.evidence_bundle_id:
                return False
            # Check chart explanations
            for chart in section.charts:
                if chart.explanation_text and not chart.explanation_evidence_refs:
                    return False
            # Check table explanations
            for table in section.tables:
                if table.explanation_text and not table.explanation_evidence_refs:
                    return False
        return True

    def get_section(self, section_id: str) -> Optional[DraftSection]:
        """Get a section by ID."""
        for section in self.sections:
            if section.section_id == section_id:
                return section
        return None

    def bump_version(self) -> None:
        """Increment version after a correction cycle."""
        self.version += 1
        self.updated_at = datetime.now(timezone.utc)
