"""Schemas for the harness preflight stage and its artifact contracts."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CheckStatus(str, Enum):
    """Verdict for a preflight or contract check."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


class ArtifactRequirement(BaseModel):
    """Declares a required artifact contract for preflight."""

    artifact_type: str
    description: str
    required: bool = True


class ArtifactPresence(BaseModel):
    """Reports presence and schema validity of an artifact."""

    artifact_type: str
    path: Optional[str] = None
    exists: bool = False
    schema_valid: Optional[bool] = None
    status: CheckStatus = CheckStatus.FAILED
    message: str = ""


class PhysicsPlanArtifact(BaseModel):
    """Minimal frozen physics plan contract produced before case generation."""

    case_id: int
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    solver: str
    turbulence_model: str
    flow_regime: str
    boundary_strategy: str
    mesh_strategy: str
    assumptions: List[str] = Field(default_factory=list)
    source_artifacts: Dict[str, str] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CaseManifestArtifact(BaseModel):
    """Frozen case manifest contract used by runtime validation."""

    case_id: int
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_directory: str
    openfoam_version: Optional[str] = None
    solver: str
    required_files: List[str] = Field(default_factory=list)
    field_files: List[str] = Field(default_factory=list)
    system_files: List[str] = Field(default_factory=list)
    constant_files: List[str] = Field(default_factory=list)
    patches: List[str] = Field(default_factory=list)
    source_artifacts: Dict[str, str] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PreflightCheck(BaseModel):
    """Result of a single preflight check."""

    check_id: str
    title: str
    status: CheckStatus
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class PreflightSummary(BaseModel):
    """Summary of a preflight report."""

    total_checks: int = 0
    passed: int = 0
    warnings: int = 0
    failed: int = 0


class PreflightReport(BaseModel):
    """Preflight report emitted before runtime execution starts."""

    report_type: str = "preflight"
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: int
    case_status: str
    can_proceed: bool
    blocking_failures: int = 0
    summary: PreflightSummary = Field(default_factory=lambda: PreflightSummary(total_checks=0, passed=0, warnings=0, failed=0))
    checks: List[PreflightCheck] = Field(default_factory=list)
    artifacts: List[ArtifactPresence] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
