"""
ReportSpec — Report standard template object.

Captures the standard structure, content, and presentation rules
for CFD analysis reports. Learned from engineer corrections and
replayable across similar cases.

Used by:
  - Report Teach (Phase 1): Template compilation target
  - Report Replay (Phase 1): Template for replicating reports
  - Postprocess Copilot (Phase 1): Chart/section order guidance
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from .base import SpecBase


class ReportSectionType(str, Enum):
    """Type of report section."""
    OVERVIEW = "overview"                # Executive summary / overview
    GEOMETRY = "geometry"                # Geometry description
    MESH = "mesh"                        # Mesh quality and details
    BOUNDARY_CONDITIONS = "boundary_conditions"  # BC setup
    SOLVER_SETTINGS = "solver_settings"  # Solver configuration
    CONVERGENCE = "convergence"          # Residual convergence
    KEY_RESULTS = "key_results"          # Key metrics and findings
    CONTOUR_PLOTS = "contour_plots"      # Contour/cloud visualizations
    CROSS_SECTIONS = "cross_sections"    # Cross-section analysis
    COMPARISON = "comparison"            # Case-to-case comparison
    ERROR_ANALYSIS = "error_analysis"    # Error and uncertainty analysis
    CONCLUSIONS = "conclusions"          # Conclusions and recommendations
    APPENDIX = "appendix"               # Supporting data
    CUSTOM = "custom"                    # Engineer-defined section


class ChartRequirement(BaseModel):
    """Specification for a required chart in the report."""

    chart_id: str = Field(description="Unique chart identifier within the report")
    chart_type: str = Field(
        description="Chart type (line, bar, contour, vector, scatter, histogram)",
    )
    title: str = Field(description="Chart title")
    description: Optional[str] = Field(
        default=None,
        description="What this chart is supposed to show",
    )

    # Data specification
    x_field: Optional[str] = Field(default=None, description="X-axis field name")
    y_field: Optional[str] = Field(default=None, description="Y-axis field name")
    fields: list[str] = Field(
        default_factory=list,
        description="Fields to include (for multi-field charts)",
    )
    section_name: Optional[str] = Field(
        default=None,
        description="Cross-section or probe name (e.g., 'inlet', 'x=0.5')",
    )
    comparison_mode: Optional[str] = Field(
        default=None,
        description="Comparison mode (overlay, side_by_side, delta)",
    )
    comparison_cases: list[str] = Field(
        default_factory=list,
        description="Case IDs to compare against",
    )

    # Presentation
    required: bool = Field(default=True, description="Whether this chart is mandatory")
    order: int = Field(default=0, description="Display order within section")
    explanation_required: bool = Field(
        default=True,
        description="Whether an explanation draft should accompany this chart",
    )


class TableRequirement(BaseModel):
    """Specification for a required table in the report."""

    table_id: str = Field(description="Unique table identifier")
    title: str = Field(description="Table title")
    description: Optional[str] = Field(
        default=None,
        description="What this table should show",
    )

    # Data specification
    columns: list[str] = Field(
        default_factory=list,
        description="Column names / field names",
    )
    rows_source: str = Field(
        default="auto",
        description="Source for row data (auto, cases, timesteps, sections)",
    )
    sort_by: Optional[str] = Field(
        default=None,
        description="Column to sort by",
    )
    sort_order: str = Field(default="asc", description="Sort order (asc/desc)")

    # Presentation
    required: bool = Field(default=True, description="Whether this table is mandatory")
    order: int = Field(default=0, description="Display order within section")
    highlight_rules: list[str] = Field(
        default_factory=list,
        description="Rules for highlighting cells (e.g., 'error > 5% → red')",
    )


class ReportSection(BaseModel):
    """Definition of a single section within a report template."""

    section_id: str = Field(description="Unique section identifier")
    section_type: ReportSectionType = Field(description="Section type")
    title: str = Field(description="Section title")
    order: int = Field(description="Display order (1-based)")
    description: Optional[str] = Field(
        default=None,
        description="What this section should cover",
    )

    # Content requirements
    charts: list[ChartRequirement] = Field(
        default_factory=list,
        description="Required charts in this section",
    )
    tables: list[TableRequirement] = Field(
        default_factory=list,
        description="Required tables in this section",
    )
    text_template: Optional[str] = Field(
        default=None,
        description="Template text with placeholders for auto-fill",
    )

    # Conditions
    required: bool = Field(default=True, description="Whether this section is mandatory")
    conditional_on: Optional[str] = Field(
        default=None,
        description="Condition for inclusion (e.g., 'has_convergence_data')",
    )


class ReportSpec(SpecBase):
    """
    Standard report template for a type of CFD analysis.

    Defines:
    - Which sections appear and in what order
    - What charts and tables are required per section
    - What explanations should accompany each visual
    - How cases should be compared

    Learned from engineer corrections: when an engineer reorders,
    deletes, or adds sections/charts, the system captures this as
    a candidate ReportSpec modification.
    """

    # Identity
    report_name: str = Field(
        description="Human-readable report template name",
    )
    description: str = Field(
        default="",
        description="What type of analysis this report covers",
    )

    # Applicable context
    applicable_simulation_types: list[str] = Field(
        default_factory=list,
        description="Simulation types this report template applies to",
    )
    applicable_task_types: list[str] = Field(
        default_factory=list,
        description="Task types this report template applies to",
    )

    # Report structure
    sections: list[ReportSection] = Field(
        default_factory=list,
        description="Ordered list of report sections",
    )

    # Global settings
    title_template: str = Field(
        default="CFD Analysis Report — {case_name}",
        description="Report title template with placeholders",
    )
    include_executive_summary: bool = Field(
        default=True,
        description="Whether to auto-generate an executive summary",
    )
    include_appendix: bool = Field(
        default=True,
        description="Whether to include an appendix section",
    )
    output_formats: list[str] = Field(
        default_factory=lambda: ["markdown", "html"],
        description="Output formats to generate",
    )

    # Embedding for similarity search (Phase 3)
    embedding_text: Optional[str] = Field(
        default=None,
        description="Text for vector embedding in similarity search",
    )

    def get_section_by_type(self, section_type: ReportSectionType) -> Optional[ReportSection]:
        """Get the first section of a given type."""
        for section in self.sections:
            if section.section_type == section_type:
                return section
        return None

    def get_all_chart_requirements(self) -> list[ChartRequirement]:
        """Get all chart requirements across all sections."""
        charts = []
        for section in self.sections:
            charts.extend(section.charts)
        return charts

    def get_all_table_requirements(self) -> list[TableRequirement]:
        """Get all table requirements across all sections."""
        tables = []
        for section in self.sections:
            tables.extend(section.tables)
        return tables

    @property
    def total_required_charts(self) -> int:
        """Count of mandatory charts."""
        return sum(
            1 for c in self.get_all_chart_requirements() if c.required
        )
