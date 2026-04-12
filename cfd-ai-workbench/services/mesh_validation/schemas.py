"""Schemas for the mesh validation stage and its artifact contracts."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class MeshValidationStatus(str, Enum):
    """Verdict for mesh validation gate."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class MeshQualityMetrics(BaseModel):
    """Raw mesh quality metrics extracted from checkMesh output."""

    mesh_ok: bool = False
    n_cells: Optional[int] = None
    n_points: Optional[int] = None
    n_faces: Optional[int] = None
    max_non_orthogonality: Optional[float] = None
    max_aspect_ratio: Optional[float] = None
    max_skewness: Optional[float] = None
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class MeshQualityThresholds(BaseModel):
    """Configurable quality thresholds for mesh validation."""

    max_non_orthogonality: float = 70.0  # degrees
    max_aspect_ratio: float = 1000.0
    max_skewness: float = 4.0
    min_cells: Optional[int] = None
    max_cells: Optional[int] = None


class MeshCheckResult(BaseModel):
    """Result of a single mesh QA check."""

    check_id: str
    title: str
    status: MeshValidationStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class MeshValidationSummary(BaseModel):
    """Summary of mesh validation checks."""

    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class MeshValidationReport(BaseModel):
    """Mesh validation report artifact emitted before solver execution."""

    report_type: str = "mesh_validation"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    case_status: str
    can_proceed: bool
    blocking_failures: int = 0
    summary: MeshValidationSummary = Field(
        default_factory=lambda: MeshValidationSummary(
            total_checks=0, passed=0, warnings=0, failed=0
        )
    )
    checks: List[MeshCheckResult] = Field(default_factory=list)
    metrics: Optional[MeshQualityMetrics] = None
    thresholds: Optional[MeshQualityThresholds] = None
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
