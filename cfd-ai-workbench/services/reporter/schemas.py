"""Reporter Schemas - Data structures for report generation"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ReportSectionStatus(str, Enum):
    """Status of a report section"""
    PRESENT = "present"
    MISSING = "missing"
    PARTIAL = "partial"
    NOT_APPLICABLE = "not_applicable"


class ReportMode(str, Enum):
    """Report generation modes"""
    TECHNICAL = "technical"
    EXECUTIVE = "executive"
    BOTH = "both"


class ReportSection(BaseModel):
    """A section in the generated report"""
    section_id: str = Field(description="Unique section identifier")
    title: str = Field(description="Section title")
    status: ReportSectionStatus = Field(
        default=ReportSectionStatus.MISSING,
        description="Section availability status"
    )
    content: Optional[str] = Field(
        default=None,
        description="Section content (markdown)"
    )
    source_artifacts: List[str] = Field(
        default_factory=list,
        description="Artifacts this section was generated from"
    )
    notes: List[str] = Field(default_factory=list)


class StepSummary(BaseModel):
    """Summary of a workflow step"""
    step_name: str = Field(description="Name of the step")
    step_number: int = Field(description="Step number in workflow")
    status: str = Field(description="Overall status of the step")
    success: bool = Field(description="Whether the step completed successfully")
    key_findings: List[str] = Field(
        default_factory=list,
        description="Key findings from this step"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Warnings from this step"
    )
    artifact_paths: Dict[str, str] = Field(
        default_factory=dict,
        description="Paths to key artifacts from this step"
    )
    summary: Optional[str] = Field(
        default=None,
        description="Human-readable summary"
    )


class CaseInfo(BaseModel):
    """Basic case information for report"""
    case_id: int
    case_name: str = Field(default="Unnamed Case")
    project_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    status: str
    simulation_type: Optional[str] = None
    solver: Optional[str] = None


class ReportManifest(BaseModel):
    """Manifest of generated report artifacts"""
    case_id: int
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    # Report files
    markdown_path: Optional[str] = Field(default=None)
    html_path: Optional[str] = Field(default=None)
    executive_summary_path: Optional[str] = Field(default=None)

    # Included sections
    included_sections: List[str] = Field(
        default_factory=list,
        description="List of included section IDs"
    )
    missing_sections: List[str] = Field(
        default_factory=list,
        description="List of missing section IDs"
    )

    # Source artifacts
    artifact_paths: Dict[str, str] = Field(
        default_factory=dict,
        description="Paths to source artifacts used"
    )

    # Metadata
    report_version: str = Field(default="1.0")
    generator: str = Field(default="cfd-ai-workbench-step7")


class ReportAssembly(BaseModel):
    """Assembled data for report generation"""
    case_id: int
    session_id: str

    # Case info
    case_info: Optional[CaseInfo] = None

    # Step summaries
    step_summaries: Dict[int, StepSummary] = Field(
        default_factory=dict,
        description="Summaries by step number"
    )

    # Key results
    key_metrics: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted key metrics"
    )
    sanity_pass: Optional[bool] = None
    risk_level: Optional[str] = None

    # Report configuration
    report_mode: ReportMode = Field(
        default=ReportMode.BOTH,
        description="What type of report to generate"
    )
    include_plots: bool = Field(
        default=True,
        description="Whether to include plots in report"
    )


class ReportGenerationRequest(BaseModel):
    """Request to generate a report"""
    case_id: int
    session_id: Optional[str] = None
    report_mode: ReportMode = Field(
        default=ReportMode.BOTH,
        description="Report generation mode"
    )
    include_executive_summary: bool = Field(
        default=True,
        description="Whether to include executive summary"
    )
    include_plots: bool = Field(
        default=True,
        description="Whether to include plots"
    )


class ReportGenerationResponse(BaseModel):
    """Response from report generation"""
    case_id: int
    success: bool
    manifest: Optional[ReportManifest] = None
    markdown_path: Optional[str] = None
    html_path: Optional[str] = None
    executive_summary_path: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
