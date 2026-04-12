"""
Schemas for the NL Postprocess service.

Defines the data structures that flow through the NL → Action → Execution pipeline.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ActionStepType(str, Enum):
    """Types of postprocess actions the system can execute."""
    LINE_CHART = "line_chart"            # Line plot (x vs y)
    BAR_CHART = "bar_chart"              # Bar chart comparison
    CONTOUR_PLOT = "contour_plot"        # Contour/cloud plot
    VECTOR_PLOT = "vector_plot"          # Vector field plot
    SCATTER_PLOT = "scatter_plot"        # Scatter plot
    HISTOGRAM = "histogram"             # Distribution histogram
    TABLE = "table"                      # Data table
    COMPARISON = "comparison"            # Side-by-side or overlay comparison
    SECTION_CUT = "section_cut"          # Cross-section extraction
    PROBE_EXTRACT = "probe_extract"      # Probe point data
    METRIC_EXTRACT = "metric_extract"    # Single metric extraction
    RESIDUAL_PLOT = "residual_plot"      # Convergence residual plot
    FIELD_STATS = "field_stats"          # Field statistics (min/max/avg)
    PROFILE_PLOT = "profile_plot"        # Profile along a line/direction
    STREAMLINES = "streamlines"          # Streamline visualization
    EXPLANATION = "explanation"          # Text explanation of results


class NLInstruction(BaseModel):
    """Structured representation of a parsed NL instruction."""

    raw_text: str = Field(description="Original natural language text")
    language: str = Field(default="zh", description="Detected language")

    # Parsed intent
    intent: str = Field(
        default="",
        description="High-level intent (compare, visualize, extract, explain, summarize)",
    )
    target_fields: list[str] = Field(
        default_factory=list,
        description="Fields to operate on (e.g., ['p', 'U'])",
    )
    target_patches: list[str] = Field(
        default_factory=list,
        description="Patches to operate on (e.g., ['inlet', 'outlet'])",
    )
    target_sections: list[str] = Field(
        default_factory=list,
        description="Sections/probes (e.g., ['x=0.5', 'centerline'])",
    )

    # Action hints
    chart_type_hint: Optional[str] = Field(
        default=None,
        description="Hint about desired chart type if mentioned",
    )
    golden_steps: list[dict] = Field(
        default_factory=list,
        description="Pre-packaged steps if matched via SimilarityEngine RAG",
    )
    comparison_mode: Optional[str] = Field(
        default=None,
        description="Comparison mode if mentioned (overlay, side_by_side, delta)",
    )
    comparison_cases: list[str] = Field(
        default_factory=list,
        description="Case IDs for comparison",
    )

    # Modifiers
    time_step: Optional[str] = Field(
        default=None,
        description="Specific time step if mentioned",
    )
    location: Optional[str] = Field(
        default=None,
        description="Spatial location if mentioned",
    )
    coordinate_axis: Optional[str] = Field(
        default=None,
        description="Axis for profiles (x, y, z)",
    )

    # Confidence
    parse_confidence: float = Field(
        default=1.0,
        ge=0.0, le=1.0,
        description="Parser's confidence in the interpretation",
    )
    ambiguities: list[str] = Field(
        default_factory=list,
        description="Detected ambiguities that may need clarification",
    )


class ActionStep(BaseModel):
    """A single executable step within an action plan."""

    step_id: str = Field(description="Unique step ID")
    step_type: ActionStepType = Field(description="Type of action")
    description: str = Field(description="Human-readable description")
    order: int = Field(description="Execution order (1-based)")

    # Parameters
    fields: list[str] = Field(
        default_factory=list,
        description="Fields to process",
    )
    patches: list[str] = Field(
        default_factory=list,
        description="Patches to process",
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Step-specific parameters",
    )

    # Output
    expected_output_type: str = Field(
        default="chart",
        description="Expected output type (chart, table, metric, text)",
    )
    explanation_required: bool = Field(
        default=True,
        description="Whether an explanation draft should be generated",
    )


class ActionPlan(BaseModel):
    """Complete execution plan derived from an NL instruction."""

    plan_id: str = Field(description="Unique plan ID")
    source_instruction: NLInstruction = Field(
        description="Original parsed instruction",
    )
    steps: list[ActionStep] = Field(
        default_factory=list,
        description="Ordered list of execution steps",
    )
    case_path: str = Field(
        default="",
        description="Target case directory",
    )
    time_step: Optional[str] = Field(
        default=None,
        description="Target time step (defaults to latest)",
    )

    # Plan metadata
    estimated_execution_time: Optional[float] = Field(
        default=None,
        description="Estimated execution time in seconds",
    )
    requires_paraview: bool = Field(
        default=False,
        description="Whether some steps need ParaView/PyVista",
    )

    @property
    def total_steps(self) -> int:
        return len(self.steps)


class StepResult(BaseModel):
    """Result of executing a single action step."""

    step_id: str = Field(description="Step that was executed")
    success: bool = Field(description="Whether execution succeeded")

    # Output
    artifact_path: Optional[str] = Field(
        default=None,
        description="Path to generated artifact (chart, table file)",
    )
    artifact_type: str = Field(
        default="chart",
        description="Type of artifact generated",
    )
    data: Optional[dict] = Field(
        default=None,
        description="Structured data output (for tables/metrics)",
    )

    # Explanation
    explanation_draft: Optional[str] = Field(
        default=None,
        description="Auto-generated explanation draft for this output",
    )

    # Errors
    error_message: Optional[str] = Field(
        default=None,
        description="Error message if execution failed",
    )


class ExecutionResult(BaseModel):
    """Complete result of executing an action plan."""

    plan_id: str = Field(description="Plan that was executed")
    success: bool = Field(description="Whether overall execution succeeded")

    # Step results
    step_results: list[StepResult] = Field(
        default_factory=list,
        description="Results for each step",
    )

    # Summary
    charts_generated: int = Field(default=0)
    tables_generated: int = Field(default=0)
    metrics_extracted: int = Field(default=0)
    explanations_generated: int = Field(default=0)

    # Overall explanation
    summary_explanation: Optional[str] = Field(
        default=None,
        description="Overall summary explanation draft",
    )

    # Warnings
    warnings: list[str] = Field(default_factory=list)

    @property
    def total_artifacts(self) -> int:
        return self.charts_generated + self.tables_generated
