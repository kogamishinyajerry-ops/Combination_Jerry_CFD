"""API response schemas for CAD quality routes."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class QualitySummaryResponse(BaseModel):
    """Compact summary payload for the Streamlit quality summary card."""

    case_id: int
    has_report: bool
    created_at: datetime | None = None
    total_issues: int | None = None
    issue_count: int | None = None
    readiness: bool | None = None
    gate_passed: bool | None = None
    issues_path: str | None = None
    topology_refs_path: str | None = None
    message: str | None = None


class QualityIssueRow(BaseModel):
    """Flattened issue row for UI tables."""

    issue_id: str
    issue_type: str
    severity: str
    detector_name: str
    message: str
    recommendation: str | None = None
    metrics: dict[str, Any] | None = None


class QualityIssuesResponse(BaseModel):
    """Issues payload returned by the lightweight issues endpoint."""

    case_id: int
    total: int
    issues: list[QualityIssueRow] = Field(default_factory=list)
