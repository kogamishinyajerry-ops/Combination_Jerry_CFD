"""Postprocessor Schemas - Data structures for result extraction"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class MetricAvailability(str, Enum):
    """Availability status for extracted metrics"""
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    ESTIMATED = "estimated"
    PARTIAL = "partial"


class KeyMetric(BaseModel):
    """A single extracted key metric"""
    metric_name: str = Field(description="Name of the metric")
    value: Optional[float] = Field(default=None, description="Numeric value if available")
    unit: str = Field(description="Unit of measurement")
    availability: MetricAvailability = Field(
        default=MetricAvailability.UNAVAILABLE,
        description="Whether the metric was successfully extracted"
    )
    source_artifact: Optional[str] = Field(
        default=None,
        description="Which artifact this metric came from"
    )
    notes: List[str] = Field(default_factory=list, description="Additional notes about extraction")

    # Optional raw value for non-numeric metrics
    raw_value: Optional[str] = Field(default=None, description="Raw string value if non-numeric")

    # Confidence for estimated values
    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence level for estimated values"
    )


class ResidualOverview(BaseModel):
    """Summary of residual convergence"""
    total_iterations: int = Field(default=0, description="Total solver iterations")
    final_residuals: Dict[str, float] = Field(
        default_factory=dict,
        description="Final residual values by field"
    )
    initial_residuals: Dict[str, float] = Field(
        default_factory=dict,
        description="Initial residual values by field"
    )
    residual_drop_orders: Dict[str, float] = Field(
        default_factory=dict,
        description="Orders of magnitude drop by field"
    )
    convergence_achieved: bool = Field(
        default=False,
        description="Whether convergence was achieved"
    )
    stalled: bool = Field(default=False, description="Whether convergence stalled")
    blowup_detected: bool = Field(default=False, description="Whether blow-up was detected")


class FlowType(str, Enum):
    """Flow type classification"""
    EXTERNAL_STEADY = "external_steady"
    INTERNAL_STEADY = "internal_steady"
    UNKNOWN = "unknown"


class ResultsSummary(BaseModel):
    """Complete results summary from postprocessing"""
    # Identification
    case_id: int = Field(description="Case ID")
    session_id: str = Field(description="Run session ID")
    extracted_at: datetime = Field(default_factory=datetime.utcnow)

    # Solver status
    solver_status: str = Field(description="Final solver status")
    solver_name: str = Field(default="simpleFoam", description="Solver used")
    exit_code: Optional[int] = Field(default=None, description="Solver exit code")

    # Flow classification
    flow_type: FlowType = Field(
        default=FlowType.UNKNOWN,
        description="Detected flow type"
    )

    # Key metrics
    key_metrics: List[KeyMetric] = Field(
        default_factory=list,
        description="Extracted key metrics"
    )

    # Residual overview
    residual_overview: Optional[ResidualOverview] = Field(
        default=None,
        description="Residual convergence summary"
    )

    # Execution info
    duration_seconds: Optional[float] = Field(default=None)
    iterations_completed: int = Field(default=0)

    # Warnings and notes
    unavailable_metrics: List[str] = Field(
        default_factory=list,
        description="List of metrics that could not be extracted"
    )
    extraction_warnings: List[str] = Field(
        default_factory=list,
        description="Warnings during extraction"
    )
    notes: List[str] = Field(default_factory=list)

    # Artifact references
    residual_plot_path: Optional[str] = Field(default=None)
    source_artifacts: Dict[str, str] = Field(
        default_factory=dict,
        description="Paths to source artifacts"
    )


class KeyMetricsCollection(BaseModel):
    """Collection of key metrics organized by category"""
    case_id: int
    session_id: str
    extracted_at: datetime = Field(default_factory=datetime.utcnow)

    # External flow metrics
    pressure_drop: Optional[KeyMetric] = None
    drag_coefficient: Optional[KeyMetric] = None
    lift_coefficient: Optional[KeyMetric] = None
    force_x: Optional[KeyMetric] = None
    force_y: Optional[KeyMetric] = None
    force_z: Optional[KeyMetric] = None

    # Internal flow metrics
    inlet_mass_flow: Optional[KeyMetric] = None
    outlet_mass_flow: Optional[KeyMetric] = None
    mass_flow_imbalance: Optional[KeyMetric] = None
    pressure_drop_inlet_outlet: Optional[KeyMetric] = None

    # Common metrics
    velocity_max: Optional[KeyMetric] = None
    velocity_min: Optional[KeyMetric] = None
    velocity_avg: Optional[KeyMetric] = None
    pressure_max: Optional[KeyMetric] = None
    pressure_min: Optional[KeyMetric] = None

    # Turbulence metrics
    turbulence_ke: Optional[KeyMetric] = None
    yplus_avg: Optional[KeyMetric] = None

    # All metrics as list
    all_metrics: List[KeyMetric] = Field(default_factory=list)

    def get_available_metrics(self) -> List[KeyMetric]:
        """Get all available metrics"""
        return [m for m in self.all_metrics if m.availability != MetricAvailability.UNAVAILABLE]

    def get_unavailable_metric_names(self) -> List[str]:
        """Get names of unavailable metrics"""
        return [m.metric_name for m in self.all_metrics if m.availability == MetricAvailability.UNAVAILABLE]


class ExtractedTable(BaseModel):
    """A table extracted from results"""
    name: str = Field(description="Table name")
    headers: List[str] = Field(description="Column headers")
    rows: List[List[Any]] = Field(description="Data rows")
    source: str = Field(description="Source file/function object")
    notes: List[str] = Field(default_factory=list)


class ExtractedTables(BaseModel):
    """Collection of extracted tables"""
    case_id: int
    session_id: str
    extracted_at: datetime = Field(default_factory=datetime.utcnow)
    tables: List[ExtractedTable] = Field(default_factory=list)


class PostprocessRequest(BaseModel):
    """Request to run postprocessing"""
    case_id: int
    session_id: str
    force_postprocess: bool = Field(
        default=False,
        description="Force postprocess even if run failed"
    )
    generate_plots: bool = Field(default=True)
    extract_tables: bool = Field(default=False)


class PostprocessResult(BaseModel):
    """Result of postprocessing"""
    case_id: int
    session_id: str
    success: bool

    # Generated artifacts
    results_summary_path: Optional[str] = None
    key_metrics_path: Optional[str] = None
    residual_plot_path: Optional[str] = None
    extracted_tables_path: Optional[str] = None

    # Summary
    metrics_extracted: int = 0
    metrics_unavailable: int = 0
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
