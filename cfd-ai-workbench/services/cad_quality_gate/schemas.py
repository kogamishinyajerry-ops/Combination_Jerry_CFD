"""
Core data schemas for CAD Quality Gate v1.

This module defines all Pydantic models for structured quality reports.
These schemas are designed to be consumed by:
- Geometry Healer (Step 3)
- Domain Builder (Step 3)
- UI Components
- Audit/Debugging tools
"""

from datetime import datetime
from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field, field_validator


class IssueSeverity(str, Enum):
    """Severity level for quality issues."""

    INFO = "info"          # Informational, doesn't block workflow
    WARNING = "warning"    # Should be reviewed but doesn't block
    ERROR = "error"        # Should be fixed before proceeding
    FATAL = "fatal"        # Cannot proceed until fixed


class IssueType(str, Enum):
    """Types of detectable quality issues."""

    # Topology issues
    NON_MANIFOLD_TOPOLOGY = "non_manifold_topology"
    OPEN_EDGE = "open_edge"
    FREE_BOUNDARY = "free_boundary"

    # Geometry issues
    SMALL_FACE = "small_face"
    TINY_FACE = "tiny_face"  # Extremely small, likely noise

    # Shape issues
    DUPLICATE_SHAPE = "duplicate_shape"
    OVERLAPPING_SOLID = "overlapping_solid"
    INTERSECTING_SOLID = "intersecting_solid"

    # Aggregate issues
    FLUID_DOMAIN_NOT_READY = "fluid_domain_not_ready"
    INCOMPLETE_GEOMETRY = "incomplete_geometry"
    UNRESOLVED_REFERENCES = "unresolved_references"


class ElementType(str, Enum):
    """Types of topological elements for references."""

    VERTEX = "vertex"
    EDGE = "edge"
    WIRE = "wire"
    FACE = "face"
    SHELL = "shell"
    SOLID = "solid"
    COMPSOLID = "compsolid"
    COMPOUND = "compound"
    SHAPE = "shape"


class TopologicalRef(BaseModel):
    """
    Reference to a specific topological element.

    This allows issues to be traced back to exact geometry elements
    for visualization, healing, or user inspection.
    """

    element_type: ElementType = Field(
        ...,
        description="Type of topological element",
    )
    index: int = Field(
        ...,
        description="Index within the parent shape (0-based)",
        ge=0,
    )
    hash_code: Optional[str] = Field(
        None,
        description="Hash code for stable reference across sessions",
    )
    description: Optional[str] = Field(
        None,
        description="Human-readable description of the element",
    )
    location: Optional[tuple[float, float, float]] = Field(
        None,
        description="Approximate location (x, y, z) for visualization",
    )
    metrics: Optional[dict[str, float]] = Field(
        None,
        description="Element-specific metrics (area, length, etc.)",
    )


class PairRef(BaseModel):
    """
    Reference to a pair of related elements.

    Used for duplicate/overlap/intersection detection where two
    elements need to be referenced together.
    """

    element1: TopologicalRef = Field(
        ...,
        description="First element reference",
    )
    element2: TopologicalRef = Field(
        ...,
        description="Second element reference",
    )
    relationship: str = Field(
        ...,
        description="Type of relationship (duplicate, overlap, intersect, etc.)",
    )
    distance: Optional[float] = Field(
        None,
        description="Distance between elements (for spatial relationships)",
        ge=0.0,
    )
    confidence: Optional[float] = Field(
        None,
        description="Confidence score for this relationship (0-1)",
        ge=0.0,
        le=1.0,
    )


class QualityIssue(BaseModel):
    """
    A single quality issue found during CAD analysis.

    This is the core output structure that all detectors must produce.
    It's designed to be consumable by automated healing and UI components.
    """

    issue_id: str = Field(
        ...,
        description="Unique identifier for this issue",
    )
    issue_type: IssueType = Field(
        ...,
        description="Type of issue detected",
    )
    severity: IssueSeverity = Field(
        ...,
        description="Severity level",
    )
    message: str = Field(
        ...,
        description="Human-readable description of the issue",
    )
    recommendation: Optional[str] = Field(
        None,
        description="Suggested fix or action",
    )

    # Topological references
    topological_ref: Optional[TopologicalRef] = Field(
        None,
        description="Reference to the problematic element",
    )
    pair_ref: Optional[PairRef] = Field(
        None,
        description="Reference for pair-based issues",
    )
    multiple_refs: Optional[list[TopologicalRef]] = Field(
        None,
        description="Multiple element references for complex issues",
    )

    # Additional metrics
    metrics: Optional[dict[str, Any]] = Field(
        None,
        description="Issue-specific metrics (thresholds, values, etc.)",
    )

    # Detector provenance
    detector_name: str = Field(
        ...,
        description="Name of the detector that found this issue",
    )
    detector_version: str = Field(
        "1.0.0",
        description="Version of the detector",
    )

    @field_validator("issue_id")
    @classmethod
    def validate_issue_id(cls, v: str) -> str:
        """Ensure issue_id is not empty."""
        if not v or not v.strip():
            raise ValueError("issue_id cannot be empty")
        return v


class QualitySummary(BaseModel):
    """
    Summary statistics for the quality report.

    Provides a high-level view of the geometry quality.
    """

    total_issues: int = Field(
        ...,
        description="Total number of issues found",
        ge=0,
    )
    info_count: int = Field(
        0,
        description="Number of info-level issues",
        ge=0,
    )
    warning_count: int = Field(
        0,
        description="Number of warnings",
        ge=0,
    )
    error_count: int = Field(
        0,
        description="Number of errors",
        ge=0,
    )
    fatal_count: int = Field(
        0,
        description="Number of fatal issues",
        ge=0,
    )

    # Readiness assessment
    readiness: bool = Field(
        ...,
        description="Whether geometry is ready for fluid domain extraction",
    )
    blocking_reasons: list[str] = Field(
        default_factory=list,
        description="Reasons why geometry is not ready (if readiness=False)",
    )

    # Issue type breakdown
    issues_by_type: dict[str, int] = Field(
        default_factory=dict,
        description="Count of issues by type",
    )

    # Geometry statistics
    geometry_stats: Optional[dict[str, Any]] = Field(
        None,
        description="Basic geometry statistics (vertex count, face count, etc.)",
    )


class DetectorResult(BaseModel):
    """
    Result from a single detector run.

    Encapsulates the output of one detector including issues,
    statistics, and metadata.
    """

    detector_name: str = Field(
        ...,
        description="Name of the detector",
    )
    detector_version: str = Field(
        "1.0.0",
        description="Detector version",
    )
    success: bool = Field(
        ...,
        description="Whether the detector completed successfully",
    )
    error_message: Optional[str] = Field(
        None,
        description="Error message if detector failed",
    )
    issues_found: list[QualityIssue] = Field(
        default_factory=list,
        description="Issues found by this detector",
    )
    metrics: Optional[dict[str, Any]] = Field(
        None,
        description="Detector-specific metrics (execution time, counts, etc.)",
    )
    raw_output: Optional[dict[str, Any]] = Field(
        None,
        description="Raw detection data for debugging",
    )


class QualityReport(BaseModel):
    """
    Complete quality report for a CAD file.

    This is the main output artifact of the CAD Quality Gate.
    It contains all detected issues, summary statistics, and metadata.
    """

    case_id: int = Field(
        ...,
        description="ID of the case being analyzed",
    )
    input_file_name: str = Field(
        ...,
        description="Original CAD file name",
    )
    analyzed_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the analysis was performed",
    )

    # Detector information
    detectors_run: list[str] = Field(
        ...,
        description="Names of detectors that were executed",
    )
    detector_results: dict[str, DetectorResult] = Field(
        default_factory=dict,
        description="Individual detector results",
    )

    # Summary and issues
    summary: QualitySummary = Field(
        ...,
        description="Summary statistics and readiness assessment",
    )
    issues: list[QualityIssue] = Field(
        ...,
        description="All issues found (aggregated from all detectors)",
    )

    # Gate decision
    gate_passed: bool = Field(
        ...,
        description="Whether the geometry passed the quality gate",
    )
    gate_decision_reason: str = Field(
        ...,
        description="Explanation of the gate decision",
    )

    # Report metadata
    report_version: str = Field(
        "1.0.0",
        description="Schema version of this report",
    )

    def model_dump_json(self, **kwargs) -> str:
        """Export to JSON with proper datetime formatting."""
        return super().model_dump_json(**kwargs)


class DetectorConfig(BaseModel):
    """
    Configuration for a single detector.

    Used to enable/disable detectors and set thresholds.
    """

    enabled: bool = Field(
        True,
        description="Whether this detector is enabled",
    )
    thresholds: dict[str, Any] = Field(
        default_factory=dict,
        description="Detector-specific threshold values",
    )
    options: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional detector options",
    )


class QualityGateConfig(BaseModel):
    """
    Complete configuration for the CAD Quality Gate.

    Defines which detectors to run and their settings.
    """

    detectors: dict[str, DetectorConfig] = Field(
        default_factory=lambda: {
            "non_manifold_detector": DetectorConfig(),
            "open_edges_detector": DetectorConfig(),
            "small_faces_detector": DetectorConfig(
                thresholds={
                    "min_face_area": 1e-6,
                    "tiny_face_threshold": 1e-9,
                }
            ),
            "duplicate_detector": DetectorConfig(
                thresholds={
                    "volume_tolerance": 0.01,
                    "position_tolerance": 1e-6,
                }
            ),
            "fluid_domain_gate": DetectorConfig(),
        },
        description="Detector configurations",
    )

    # Gate settings
    fail_on_fatal: bool = Field(
        True,
        description="Whether to fail the gate on fatal issues",
    )
    fail_on_error: bool = Field(
        False,
        description="Whether to fail the gate on error-level issues",
    )
    max_issues_per_type: int = Field(
        1000,
        description="Maximum issues to report per type (prevents memory issues)",
        ge=1,
    )
