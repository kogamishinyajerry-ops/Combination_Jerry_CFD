"""Runner Schemas - Data structures for OpenFOAM execution"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class RunPhase(str, Enum):
    """Phases of OpenFOAM execution"""
    CHECKMESH = "checkmesh"
    SOLVER = "solver"


class RunStatus(str, Enum):
    """Status of a run execution"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    INTERRUPTED = "interrupted"


class SolverStartupStatus(str, Enum):
    """Solver startup detection status"""
    NOT_STARTED = "not_started"
    STARTUP_SUCCESS = "startup_success"
    STARTUP_FAILURE = "startup_failure"
    RUNNING = "running"
    COMPLETED = "completed"
    DIVERGED = "diverged"
    TIMEOUT = "timeout"
    INTERRUPTED = "interrupted"


class RunSession(BaseModel):
    """Complete run session record"""
    session_id: str = Field(description="Unique session identifier")
    case_id: int = Field(description="Associated case ID")
    phase: RunPhase = Field(description="Execution phase")
    solver_name: Optional[str] = Field(default=None, description="Solver name if phase=solver")

    # Execution details
    command: str = Field(default="simpleFoam", description="Full command executed")
    working_dir: str = Field(default="", description="Working directory")

    # Timing
    started_at: datetime = Field(default_factory=datetime.utcnow, description="Run start time")
    finished_at: Optional[datetime] = Field(default=None, description="Run end time")
    duration_seconds: Optional[float] = Field(default=None, description="Run duration")

    # Results
    exit_code: Optional[int] = Field(default=None, description="Process exit code")
    status: RunStatus = Field(default=RunStatus.PENDING)

    # Artifacts
    stdout_path: Optional[str] = Field(default=None)
    stderr_path: Optional[str] = Field(default=None)
    log_path: Optional[str] = Field(default=None)

    # Notes
    notes: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RuntimeStatus(BaseModel):
    """Runtime status detection results"""
    case_id: int
    session_id: str

    # Startup detection
    startup_status: SolverStartupStatus = Field(default=SolverStartupStatus.NOT_STARTED)
    startup_messages: List[str] = Field(default_factory=list)

    # Solver progress
    solver_started: bool = Field(default=False)
    solver_completed: bool = Field(default=False)
    diverged: bool = Field(default=False)
    timeout_occurred: bool = Field(default=False)
    interrupted: bool = Field(default=False)

    # Iteration tracking
    last_observed_iteration: Optional[int] = Field(default=None)
    last_observed_time: Optional[float] = Field(default=None)

    # Warnings
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)

    # Timestamps
    detected_at: datetime = Field(default_factory=datetime.utcnow)


class ResidualFieldRecord(BaseModel):
    """Residual record for a single field"""
    field_name: str = Field(description="Field name (U, p, k, epsilon, etc.)")

    # Residual values
    initial_residual: Optional[float] = Field(default=None)
    final_residual: Optional[float] = Field(default=None)
    latest_residual: Optional[float] = Field(default=None)

    # Statistics
    min_residual: Optional[float] = Field(default=None)
    max_residual: Optional[float] = Field(default=None)

    # Iteration info
    iteration_count: int = Field(default=0)
    first_iteration: Optional[int] = Field(default=None)
    last_iteration: Optional[int] = Field(default=None)

    # Convergence
    converged: bool = Field(default=False)
    convergence_achieved_at: Optional[int] = Field(default=None)


class ResidualSummary(BaseModel):
    """Summary of all field residuals"""
    case_id: int
    session_id: str

    # Field records
    field_records: List[ResidualFieldRecord] = Field(default_factory=list)

    # Overall statistics
    total_iterations: int = Field(default=0)
    total_time_steps: int = Field(default=0)

    # Convergence assessment
    convergence_hint: str = Field(
        default="unknown",
        description="Convergence assessment: converging, converged, diverging, unknown"
    )
    all_fields_converged: bool = Field(default=False)

    # Warnings
    warnings: List[str] = Field(default_factory=list)

    # Timestamps
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


class RunConfig(BaseModel):
    """Configuration for a run execution"""
    # Timeouts
    checkmesh_timeout_seconds: int = Field(default=300, ge=10)
    solver_timeout_seconds: int = Field(default=3600, ge=60)

    # Execution
    run_phase: RunPhase = Field(default=RunPhase.SOLVER)
    force_run_when_not_ready: bool = Field(default=False)

    # Retry
    allow_auto_retry: bool = Field(default=True)
    max_retry_count: int = Field(default=1, ge=0, le=3)

    # Monitoring
    residual_check_interval: int = Field(default=10, ge=1)

    # Output
    capture_stdout: bool = Field(default=True)
    capture_stderr: bool = Field(default=True)
    save_logs_to_artifacts: bool = Field(default=True)


class RunSessionRecord(BaseModel):
    """Complete record of a run session with all artifacts"""
    case_id: int
    session_id: str

    # Run session
    run_session: RunSession

    # Runtime status (if available)
    runtime_status: Optional[RuntimeStatus] = None

    # Residual summary (if available)
    residual_summary: Optional[ResidualSummary] = None

    # Artifact paths
    artifact_paths: Dict[str, str] = Field(default_factory=dict)

    # Metadata (for mesh quality, etc.)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# P2-M2A: Runtime Reliability Schemas
# =============================================================================

class RuntimeErrorCategory(str, Enum):
    """Categories of runtime errors for classification"""
    MESH_QUALITY = "mesh_quality"
    BOUNDARY_CONDITION = "boundary_condition"
    DIVERGENCE = "divergence"
    TIMEOUT = "timeout"
    SOLVER_CRASH = "solver_crash"
    CONFIGURATION = "configuration"
    RESOURCE = "resource"
    IO_ERROR = "io_error"
    UNKNOWN = "unknown"


class RuntimeErrorSeverity(str, Enum):
    """Severity levels for runtime errors"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    FATAL = "fatal"


class StructuredRuntimeError(BaseModel):
    """Structured error record for runtime failures"""
    error_id: str = Field(description="Unique error identifier")
    session_id: str = Field(description="Associated session ID")
    case_id: int = Field(description="Associated case ID")

    # Error classification
    category: RuntimeErrorCategory = Field(description="Error category")
    severity: RuntimeErrorSeverity = Field(description="Error severity")

    # Error details
    error_code: Optional[str] = Field(default=None, description="OpenFOAM error code if available")
    message: str = Field(description="Human-readable error message")
    raw_error_text: Optional[str] = Field(default=None, description="Raw error output")

    # Context
    iteration: Optional[int] = Field(default=None, description="Iteration at which error occurred")
    time_step: Optional[float] = Field(default=None, description="Time step at which error occurred")
    field_name: Optional[str] = Field(default=None, description="Field involved in error")

    # Suggestions
    suggested_fix: Optional[str] = Field(default=None, description="Suggested fix from analyzer")
    related_patches: List[str] = Field(default_factory=list, description="Related boundary patches")

    # Timestamps
    detected_at: datetime = Field(default_factory=datetime.utcnow)

    def to_artifact_dict(self) -> Dict[str, Any]:
        """Convert to artifact-compatible dictionary"""
        return self.model_dump(mode="json")


class RunTriggerType(str, Enum):
    """Types of run triggers"""
    INITIAL = "initial"
    RETRY = "retry"
    MANUAL_RERUN = "manual_rerun"
    PATCH_RERUN = "patch_rerun"


class RunOutcome(str, Enum):
    """Outcomes of run sessions"""
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    DIVERGED = "diverged"
    INTERRUPTED = "interrupted"


class RunHistoryRecord(BaseModel):
    """Complete history record for a run attempt"""
    history_id: str = Field(description="Unique history record ID")
    case_id: int = Field(description="Associated case ID")
    attempt_number: int = Field(description="Attempt number (1-indexed)", ge=1)

    # Session linkage
    session_id: str = Field(description="Session ID for this attempt")
    parent_session_id: Optional[str] = Field(default=None, description="Parent session if retry/rerun")

    # Trigger information
    trigger_type: RunTriggerType = Field(description="What triggered this run")
    trigger_reason: Optional[str] = Field(default=None, description="Reason for retry/rerun")

    # Outcome
    outcome: RunOutcome = Field(description="Run outcome")
    exit_code: Optional[int] = Field(default=None, description="Process exit code")

    # Timing
    started_at: datetime = Field(description="Run start time")
    finished_at: Optional[datetime] = Field(default=None, description="Run finish time")
    duration_seconds: Optional[float] = Field(default=None, description="Run duration")

    # Results summary
    iterations_completed: Optional[int] = Field(default=None, description="Iterations completed")
    convergence_achieved: bool = Field(default=False, description="Whether convergence was achieved")

    # Error information
    error: Optional[StructuredRuntimeError] = Field(default=None, description="Error if failed")

    # Patch information (if patch_rerun)
    patches_applied: List[str] = Field(default_factory=list, description="Patches applied before this run")

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def to_artifact_dict(self) -> Dict[str, Any]:
        """Convert to artifact-compatible dictionary"""
        return self.model_dump(mode="json")


class UnifiedRunResponse(BaseModel):
    """Unified response format for all run-related API endpoints"""
    case_id: int
    session_id: str
    history_id: Optional[str] = Field(default=None, description="History record ID if available")

    # Status
    status: RunStatus = Field(description="Current run status")
    outcome: Optional[RunOutcome] = Field(default=None, description="Final outcome if completed")
    trigger_type: Optional[RunTriggerType] = Field(default=None, description="Trigger type")

    # Timing
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
    duration_seconds: Optional[float] = Field(default=None)

    # Progress
    phase: Optional[RunPhase] = Field(default=None)
    iteration: Optional[int] = Field(default=None)
    convergence_hint: Optional[str] = Field(default=None)

    # Results (populated when completed)
    exit_code: Optional[int] = Field(default=None)
    iterations_completed: Optional[int] = Field(default=None)
    convergence_achieved: Optional[bool] = Field(default=None)

    # Error information
    error_category: Optional[RuntimeErrorCategory] = Field(default=None)
    error_message: Optional[str] = Field(default=None)
    error_severity: Optional[RuntimeErrorSeverity] = Field(default=None)

    # Warnings
    warnings: List[str] = Field(default_factory=list)

    # Message
    message: str = Field(default="")

    # Polling URL
    poll_url: Optional[str] = Field(default=None, description="URL for status polling")

    # Metadata
    attempt_number: Optional[int] = Field(default=None)
    parent_session_id: Optional[str] = Field(default=None)


class RunHistoryListResponse(BaseModel):
    """Response for run history list endpoint"""
    case_id: int
    total_attempts: int
    successful_attempts: int
    failed_attempts: int
    last_outcome: Optional[RunOutcome]
    history: List[RunHistoryRecord]
