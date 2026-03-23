"""Reviewer/Corrector Schemas - Data structures for error classification and patching"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ErrorType(str, Enum):
    """Classification of OpenFOAM error types"""
    MESH_QUALITY_ISSUE = "mesh_quality_issue"
    BOUNDARY_CONDITION_ISSUE = "boundary_condition_issue"
    DICTIONARY_SYNTAX_ISSUE = "dictionary_syntax_issue"
    SOLVER_SETUP_ISSUE = "solver_setup_issue"
    NUMERICAL_INSTABILITY = "numerical_instability"
    FILE_PATH_ISSUE = "file_path_issue"
    RUNTIME_SYSTEM_ISSUE = "runtime_system_issue"
    UNKNOWN = "unknown"


class PatchType(str, Enum):
    """Types of patches that can be applied"""
    BOUNDARY_PATCH = "boundary_patch"
    DICTIONARY_PATCH = "dictionary_patch"
    TURBULENCE_PATCH = "turbulence_patch"
    FILE_CREATION_PATCH = "file_creation_patch"


class RetryableStatus(str, Enum):
    """Whether an error is retryable"""
    YES = "yes"
    NO = "no"
    MAYBE = "maybe"


class ReviewReport(BaseModel):
    """Review report for a run session"""
    report_id: str = Field(description="Unique report identifier")
    case_id: int
    session_id: str

    # Review timing
    reviewed_at: datetime = Field(default_factory=datetime.utcnow)

    # Primary error classification
    primary_error_type: ErrorType = Field(default=ErrorType.UNKNOWN)
    secondary_error_types: List[ErrorType] = Field(default_factory=list)

    # Retry assessment
    retryable: RetryableStatus = Field(default=RetryableStatus.NO)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)

    # Evidence
    evidence_lines: List[str] = Field(
        default_factory=list,
        description="Log lines that support the error classification"
    )
    error_messages: List[str] = Field(default_factory=list)

    # Recommendations
    recommended_patch_types: List[PatchType] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)

    # Summary
    summary: str = Field(default="No issues detected")
    notes: List[str] = Field(default_factory=list)

    # Classification details
    classification_method: str = Field(
        default="rule_based",
        description="Method used for classification: rule_based, llm_assisted"
    )


class RetryDecision(BaseModel):
    """Decision on whether to retry the run"""
    case_id: int
    session_id: str

    # Decision
    should_retry: bool = Field(default=False)
    reason: str = Field(default="")

    # Patch plan
    patch_types: List[PatchType] = Field(default_factory=list)
    target_files: List[str] = Field(default_factory=list)

    # Retry limits
    max_retry_allowed: int = Field(default=1, ge=0, le=3)
    retry_count: int = Field(default=0, ge=0)
    retries_remaining: int = Field(default=1, ge=0)

    # Confidence
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)

    # Timestamps
    decided_at: datetime = Field(default_factory=datetime.utcnow)
    notes: List[str] = Field(default_factory=list)


class PatchRecord(BaseModel):
    """Record of an applied patch"""
    patch_id: str = Field(description="Unique patch identifier")
    case_id: int
    session_id: str

    # Patch details
    patch_type: PatchType
    target_files: List[str] = Field(default_factory=list)
    description: str = Field(default="")

    # Changes made
    changes: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of changes made"
    )

    # Result
    success: bool = Field(default=False)
    applied_at: datetime = Field(default_factory=datetime.utcnow)
    notes: List[str] = Field(default_factory=list)


class FinalRunOutcome(BaseModel):
    """Final outcome of a run session with retries"""
    case_id: int
    original_session_id: str
    final_session_id: Optional[str] = None

    # Overall success
    run_success: bool = Field(default=False)

    # Review status
    review_status: str = Field(
        default="pending",
        description="pending, reviewed, completed, failed"
    )

    # Retry tracking
    retry_attempted: bool = Field(default=False)
    retry_count: int = Field(default=0)
    retry_success: bool = Field(default=False)

    # Blocking reasons
    blocking_reasons: List[str] = Field(default_factory=list)

    # Next step recommendation
    recommended_next_step: str = Field(default="review_run_output")

    # Artifacts
    session_records: List[str] = Field(default_factory=list)
    patch_records: List[str] = Field(default_factory=list)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
