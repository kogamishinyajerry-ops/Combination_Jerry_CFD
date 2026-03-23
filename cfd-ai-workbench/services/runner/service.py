"""Runner Service - OpenFOAM execution orchestration"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, EventType
from core.persistence import get_governance

from .config import RunnerConfig, OpenFOAMEnvironment
from .schemas import (
    RunPhase,
    RunStatus,
    RunSession,
    RunConfig,
    RuntimeStatus,
    ResidualSummary,
    RunSessionRecord,
    # P2-M2A: Runtime reliability schemas
    RunHistoryRecord,
    RunTriggerType,
    RunOutcome,
    StructuredRuntimeError,
    RuntimeErrorCategory,
    RuntimeErrorSeverity,
    UnifiedRunResponse,
    RunHistoryListResponse,
)
from .environment import create_environment_wrapper, EnvironmentWrapper, ExecutionResult
from .monitor import RuntimeMonitor

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class RunnerService:
    """
    Service for executing OpenFOAM commands and managing run sessions.

    Responsibilities:
    - Execute checkMesh and solver commands
    - Capture output and manage artifacts
    - Track run sessions and status
    - Integrate with runtime monitoring
    - Persist session data to disk
    - Write CaseEvent records for audit trail
    - Create Artifact database records
    """

    def __init__(
        self,
        config: Optional[RunnerConfig] = None,
        db_session: Optional["Session"] = None,
    ):
        self.config = config or RunnerConfig()
        self.env_wrapper = create_environment_wrapper(self.config.openfoam)
        self.monitor = RuntimeMonitor()
        self._sessions: dict[str, RunSessionRecord] = {}
        self._artifact_store = None
        self._db_session = db_session

    def _get_artifact_store(self):
        """Get or create the artifact store"""
        if self._artifact_store is None:
            from core.storage.artifact_store import get_artifact_store
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def _get_db_session(self) -> Optional["Session"]:
        """Get database session if available"""
        return self._db_session

    def _update_case_status(
        self,
        case_id: int,
        new_status: str,
        db: Session,
    ) -> bool:
        """Update case status in database."""
        try:
            from core.domain.models import Case

            case = db.query(Case).filter(Case.id == case_id).first()
            if case:
                old_status = case.status
                case.status = new_status
                db.commit()
                return True
            return False
        except Exception as e:
            logger.warning(f"Failed to update case status: {e}")
            if db:
                db.rollback()
            return False

    def _create_artifact_record(
        self,
        case_id: int,
        artifact_type: str,
        relative_path: str,
        file_path: Path,
        db: Session,
        metadata: Optional[dict] = None,
    ) -> bool:
        """
        Create an Artifact database record.

        Returns True if successful, False otherwise.
        """
        try:
            from core.domain.models import Artifact
            from core.domain.enums import ArtifactStatus

            size_bytes = file_path.stat().st_size if file_path.exists() else None

            artifact = Artifact(
                case_id=case_id,
                artifact_type=artifact_type,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
                file_path=str(file_path),
                metadata_json=metadata,
                size_bytes=size_bytes,
            )
            db.add(artifact)
            db.commit()
            logger.debug(f"Created artifact record: {artifact_type} for case {case_id}")
            return True
        except Exception as e:
            logger.warning(f"Failed to create artifact record: {e}")
            if db:
                db.rollback()
            return False

    def run_checkmesh(
        self,
        case_id: int,
        case_dir: Path,
        db: Session,
        run_config: Optional[RunConfig] = None,
    ) -> RunSessionRecord:
        """
        Execute checkMesh on the case directory.

        Args:
            case_id: Case identifier
            case_dir: Path to the OpenFOAM case directory
            db: Database session for governance
            run_config: Optional run configuration

        Returns:
            RunSessionRecord with execution results
        """
        from core.domain.enums import CaseStatus, EventType

        run_config = run_config or RunConfig()
        session_id = self._generate_session_id()

        # Initialize governance
        gov = get_governance(db, "runner")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting checkMesh session {session_id}",
            metadata={"session_id": session_id, "phase": "checkmesh"},
        )

        # Update case status to running
        self._update_case_status(case_id, CaseStatus.RUNNING.value, db)

        # Create session record
        session = RunSession(
            session_id=session_id,
            case_id=case_id,
            phase=RunPhase.CHECKMESH,
            command=self.config.openfoam.checkmesh_command,
            working_dir=str(case_dir),
            started_at=datetime.utcnow(),
            status=RunStatus.RUNNING,
        )

        record = RunSessionRecord(
            case_id=case_id,
            session_id=session_id,
            run_session=session,
        )

        try:
            # Execute checkMesh
            result = self.env_wrapper.execute(
                command=self.config.openfoam.checkmesh_command,
                working_dir=case_dir,
                timeout_seconds=run_config.checkmesh_timeout_seconds,
            )

            # Update session with results
            session.finished_at = datetime.utcnow()
            session.duration_seconds = (session.finished_at - session.started_at).total_seconds()
            session.exit_code = result.exit_code

            # Determine status
            if result.timed_out:
                session.status = RunStatus.TIMEOUT
            elif result.interrupted:
                session.status = RunStatus.INTERRUPTED
            elif result.exit_code == 0:
                session.status = RunStatus.SUCCESS
            else:
                session.status = RunStatus.FAILED

            # Analyze mesh quality
            mesh_quality = self.monitor.check_mesh_quality(result.stdout + result.stderr)
            record.metadata = {"mesh_quality": mesh_quality}

            # Store session in memory
            self._sessions[session_id] = record

            # Persist to disk and create artifact records
            if run_config.save_logs_to_artifacts:
                self._persist_session(case_id, session_id, record, result, db)

            # Write completion event via governance
            if session.status == RunStatus.SUCCESS:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"checkMesh completed successfully",
                    metadata={"session_id": session_id, "mesh_ok": mesh_quality.get("mesh_ok")},
                )
            else:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"checkMesh failed with status {session.status.value}",
                    metadata={"session_id": session_id, "exit_code": result.exit_code},
                )

            return record

        except Exception as e:
            session.status = RunStatus.FAILED
            session.finished_at = datetime.utcnow()
            session.duration_seconds = (session.finished_at - session.started_at).total_seconds()
            record.notes.append(f"Exception: {str(e)}")

            gov.emit_failed(
                case_id=case_id,
                message=f"checkMesh failed with exception: {str(e)}",
                error=e,
                metadata={"session_id": session_id},
            )

            raise

    def run_solver(
        self,
        case_id: int,
        case_dir: Path,
        db: Session,
        solver_name: str = "simpleFoam",
        run_config: Optional[RunConfig] = None,
    ) -> RunSessionRecord:
        """
        Execute OpenFOAM solver on the case directory.

        Args:
            case_id: Case identifier
            case_dir: Path to the OpenFOAM case directory
            db: Database session for governance
            solver_name: Name of the solver (simpleFoam, pimpleFoam)
            run_config: Optional run configuration

        Returns:
            RunSessionRecord with execution results
        """
        from core.domain.enums import CaseStatus, EventType

        run_config = run_config or RunConfig()
        session_id = self._generate_session_id()

        # Initialize governance
        gov = get_governance(db, "runner")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting {solver_name} session {session_id}",
            metadata={"session_id": session_id, "phase": "solver", "solver_name": solver_name},
        )

        # Determine solver command
        if solver_name.lower() == "simplefoam":
            command = self.config.openfoam.simplefoam_command
        elif solver_name.lower() == "pimplefoam":
            command = self.config.openfoam.pimplefoam_command
        else:
            command = solver_name

        # Create session record
        session = RunSession(
            session_id=session_id,
            case_id=case_id,
            phase=RunPhase.SOLVER,
            solver_name=solver_name,
            command=command,
            working_dir=str(case_dir),
            started_at=datetime.utcnow(),
            status=RunStatus.RUNNING,
        )

        record = RunSessionRecord(
            case_id=case_id,
            session_id=session_id,
            run_session=session,
        )

        try:
            # Execute solver
            result = self.env_wrapper.execute(
                command=command,
                working_dir=case_dir,
                timeout_seconds=run_config.solver_timeout_seconds,
            )

            # Update session with results
            session.finished_at = datetime.utcnow()
            session.duration_seconds = (session.finished_at - session.started_at).total_seconds()
            session.exit_code = result.exit_code

            # Determine status
            if result.timed_out:
                session.status = RunStatus.TIMEOUT
            elif result.interrupted:
                session.status = RunStatus.INTERRUPTED
            elif result.exit_code == 0:
                session.status = RunStatus.SUCCESS
            else:
                session.status = RunStatus.FAILED

            # Analyze log for runtime status and residuals
            log_content = result.stdout + "\n" + result.stderr
            runtime_status, residual_summary = self.monitor.analyze_log(
                log_content=log_content,
                session_id=session_id,
                case_id=case_id,
            )

            record.runtime_status = runtime_status
            record.residual_summary = residual_summary

            # Store session in memory
            self._sessions[session_id] = record

            # Persist to disk and create artifact records
            if run_config.save_logs_to_artifacts:
                self._persist_session(case_id, session_id, record, result, db)

            # Emit completion event via governance
            if session.status == RunStatus.SUCCESS:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"{solver_name} completed successfully",
                    artifacts=[
                        {
                            "artifact_type": ArtifactType.RUN_SESSION,
                            "content": record,
                            "relative_path": f"artifacts/runs/{session_id}/run_session.json",
                        },
                        {
                            "artifact_type": ArtifactType.RESIDUAL_SUMMARY,
                            "content": residual_summary,
                            "relative_path": f"artifacts/runs/{session_id}/residual_summary.json",
                        },
                    ] if residual_summary else [],
                    metadata={
                        "session_id": session_id,
                        "iterations": residual_summary.total_iterations if residual_summary else 0,
                        "solver_name": solver_name,
                    },
                )
                self._update_case_status(case_id, CaseStatus.REVIEWED.value, db)
            else:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"{solver_name} failed with status {session.status.value}",
                    metadata={"session_id": session_id, "exit_code": result.exit_code},
                )

            return record

        except Exception as e:
            session.status = RunStatus.FAILED
            session.finished_at = datetime.utcnow()
            session.duration_seconds = (session.finished_at - session.started_at).total_seconds()
            record.notes.append(f"Exception: {str(e)}")

            gov.emit_failed(
                case_id=case_id,
                message=f"{solver_name} failed with exception: {str(e)}",
                error=e,
                metadata={"session_id": session_id},
            )

            raise

    def run_full(
        self,
        case_id: int,
        case_dir: Path,
        db: Session,
        solver_name: str = "simpleFoam",
        run_config: Optional[RunConfig] = None,
    ) -> dict:
        """
        Execute full run: checkMesh + solver.

        Returns dict with both session records.
        """
        run_config = run_config or RunConfig()

        # Run checkMesh first
        checkmesh_record = self.run_checkmesh(
            case_id=case_id,
            case_dir=case_dir,
            db=db,
            run_config=run_config,
        )

        # Check if mesh is OK before running solver
        mesh_quality = checkmesh_record.metadata.get("mesh_quality", {})
        mesh_ok = mesh_quality.get("mesh_ok", False)

        result = {
            "checkmesh": checkmesh_record,
            "solver": None,
            "proceeded_to_solver": False,
            "blocked_reason": None,
        }

        # Only proceed to solver if mesh is OK or force run
        if mesh_ok or run_config.force_run_when_not_ready:
            result["proceeded_to_solver"] = True
            result["solver"] = self.run_solver(
                case_id=case_id,
                case_dir=case_dir,
                db=db,
                solver_name=solver_name,
                run_config=run_config,
            )
        else:
            result["blocked_reason"] = "checkMesh failed and force_run_when_not_ready is False"

        return result

    def get_session(self, session_id: str) -> Optional[RunSessionRecord]:
        """Get a session record by ID"""
        return self._sessions.get(session_id)

    def get_sessions_for_case(self, case_id: int) -> list[RunSessionRecord]:
        """Get all session records for a case"""
        return [s for s in self._sessions.values() if s.case_id == case_id]

    def is_environment_available(self) -> bool:
        """Check if OpenFOAM environment is available"""
        return self.env_wrapper.is_available()

    def load_session_from_disk(self, case_id: int, session_id: str) -> Optional[RunSessionRecord]:
        """Load a session record from disk"""
        store = self._get_artifact_store()
        return store.load_run_session(case_id, session_id, RunSessionRecord)

    def list_disk_sessions(self, case_id: int) -> list[str]:
        """List all session IDs stored on disk for a case"""
        store = self._get_artifact_store()
        return store.list_run_sessions(case_id)

    def _persist_session(
        self,
        case_id: int,
        session_id: str,
        record: RunSessionRecord,
        result: ExecutionResult,
        db: Session,
    ) -> None:
        """
        Persist session data to disk and create database records.

        This method:
        1. Saves session JSON and logs to filesystem
        2. Creates Artifact database records for each saved file
        """
        from core.domain.enums import ArtifactType

        try:
            store = self._get_artifact_store()

            # Save run session JSON
            session_path = store.save_run_session(case_id, session_id, record)
            if session_path:
                record.run_session.session_path = str(session_path)
                # Create artifact record
                self._create_artifact_record(
                    case_id=case_id,
                    artifact_type=ArtifactType.RUN_SESSION.value,
                    relative_path=f"artifacts/case_{case_id}/runs/{session_id}/run_session.json",
                    file_path=session_path,
                    db=db,
                    metadata={
                        "phase": record.run_session.phase.value,
                        "status": record.run_session.status.value,
                        "session_id": session_id,
                    },
                )

            # Save stdout log
            if result.stdout:
                stdout_path = store.save_log_file(case_id, session_id, "stdout", result.stdout)
                record.run_session.stdout_path = str(stdout_path)
                # Create artifact record
                self._create_artifact_record(
                    case_id=case_id,
                    artifact_type=ArtifactType.SOLVER_LOG.value,
                    relative_path=f"artifacts/case_{case_id}/runs/{session_id}/stdout.log",
                    file_path=stdout_path,
                    db=db,
                    metadata={"log_type": "stdout", "session_id": session_id},
                )

            # Save stderr log
            if result.stderr:
                stderr_path = store.save_log_file(case_id, session_id, "stderr", result.stderr)
                record.run_session.stderr_path = str(stderr_path)
                # Create artifact record
                self._create_artifact_record(
                    case_id=case_id,
                    artifact_type=ArtifactType.SOLVER_LOG.value,
                    relative_path=f"artifacts/case_{case_id}/runs/{session_id}/stderr.log",
                    file_path=stderr_path,
                    metadata={"log_type": "stderr", "session_id": session_id},
                )

            # Save runtime status
            if record.runtime_status:
                status_path = store.save_runtime_status(case_id, session_id, record.runtime_status)
                if status_path:
                    # Create artifact record
                    self._create_artifact_record(
                        case_id=case_id,
                        artifact_type=ArtifactType.RUNTIME_STATUS.value,
                        relative_path=f"artifacts/case_{case_id}/runs/{session_id}/runtime_status.json",
                        file_path=status_path,
                        metadata={"session_id": session_id},
                    )

            # Save residual summary
            if record.residual_summary:
                residual_path = store.save_residual_summary(case_id, session_id, record.residual_summary)
                if residual_path:
                    # Create artifact record
                    self._create_artifact_record(
                        case_id=case_id,
                        artifact_type=ArtifactType.RESIDUAL_SUMMARY.value,
                        relative_path=f"artifacts/case_{case_id}/runs/{session_id}/residual_summary.json",
                        file_path=residual_path,
                        metadata={"session_id": session_id},
                    )

        except Exception as e:
            # P1-1 FIX: Log exception instead of silently swallowing
            logger.warning(f"Failed to persist session {session_id}: {e}")
            # Store warning in metadata (notes field doesn't exist on RunSessionRecord)
            record.metadata["persistence_warning"] = f"Artifact persistence failed: {e}"

    def _generate_session_id(self) -> str:
        """Generate a unique session ID"""
        return f"run_{uuid.uuid4().hex[:12]}"

    # =========================================================================
    # P2-M2A: Run History Tracking Methods
    # =========================================================================

    def _generate_history_id(self) -> str:
        """Generate a unique history record ID"""
        return f"hist_{uuid.uuid4().hex[:12]}"

    def _determine_run_outcome(self, session: RunSession) -> RunOutcome:
        """Determine run outcome from session status"""
        if session.status == RunStatus.SUCCESS:
            return RunOutcome.SUCCESS
        elif session.status == RunStatus.TIMEOUT:
            return RunOutcome.TIMEOUT
        elif session.status == RunStatus.INTERRUPTED:
            return RunOutcome.INTERRUPTED
        else:
            return RunOutcome.FAILED

    def _classify_runtime_error(
        self,
        session: RunSession,
        runtime_status: Optional[RuntimeStatus],
        residual_summary: Optional[ResidualSummary],
    ) -> Optional[StructuredRuntimeError]:
        """Classify runtime error from session results"""
        if session.status == RunStatus.SUCCESS:
            return None

        # Determine error category
        category = RuntimeErrorCategory.UNKNOWN
        message = f"Run failed with status {session.status.value}"

        if session.status == RunStatus.TIMEOUT:
            category = RuntimeErrorCategory.TIMEOUT
            message = "Run exceeded timeout limit"
        elif runtime_status:
            if runtime_status.diverged:
                category = RuntimeErrorCategory.DIVERGENCE
                message = "Solver diverged during execution"
            elif runtime_status.errors:
                # Check for specific error patterns
                error_text = " ".join(runtime_status.errors).lower()
                if "mesh" in error_text:
                    category = RuntimeErrorCategory.MESH_QUALITY
                elif "boundary" in error_text:
                    category = RuntimeErrorCategory.BOUNDARY_CONDITION
                elif "config" in error_text or "setup" in error_text:
                    category = RuntimeErrorCategory.CONFIGURATION
                message = runtime_status.errors[0] if runtime_status.errors else message

        # Determine severity
        severity = RuntimeErrorSeverity.ERROR
        if session.status == RunStatus.FAILED and session.exit_code and session.exit_code != 0:
            severity = RuntimeErrorSeverity.CRITICAL

        return StructuredRuntimeError(
            error_id=f"err_{uuid.uuid4().hex[:12]}",
            session_id=session.session_id,
            case_id=session.case_id,
            category=category,
            severity=severity,
            message=message,
            raw_error_text=None,  # Could be populated from logs
            iteration=runtime_status.last_observed_iteration if runtime_status else None,
            detected_at=datetime.utcnow(),
        )

    def create_run_history_record(
        self,
        record: RunSessionRecord,
        trigger_type: RunTriggerType = RunTriggerType.INITIAL,
        parent_session_id: Optional[str] = None,
        trigger_reason: Optional[str] = None,
        patches_applied: Optional[list[str]] = None,
    ) -> RunHistoryRecord:
        """
        Create a run history record from a completed session.

        Args:
            record: The run session record
            trigger_type: What triggered this run
            parent_session_id: Parent session if retry/rerun
            trigger_reason: Reason for retry/rerun
            patches_applied: Patches applied before this run

        Returns:
            RunHistoryRecord for tracking
        """
        session = record.run_session

        # Determine attempt number
        existing_history = self.get_run_history_for_case(session.case_id)
        attempt_number = len(existing_history) + 1

        # Determine outcome
        outcome = self._determine_run_outcome(session)

        # Classify error if failed
        error = self._classify_runtime_error(
            session=session,
            runtime_status=record.runtime_status,
            residual_summary=record.residual_summary,
        )

        # Determine convergence
        convergence_achieved = False
        iterations_completed = None
        if record.residual_summary:
            iterations_completed = record.residual_summary.total_iterations
            convergence_achieved = record.residual_summary.all_fields_converged

        history_record = RunHistoryRecord(
            history_id=self._generate_history_id(),
            case_id=session.case_id,
            attempt_number=attempt_number,
            session_id=session.session_id,
            parent_session_id=parent_session_id,
            trigger_type=trigger_type,
            trigger_reason=trigger_reason,
            outcome=outcome,
            exit_code=session.exit_code,
            started_at=session.started_at,
            finished_at=session.finished_at,
            duration_seconds=session.duration_seconds,
            iterations_completed=iterations_completed,
            convergence_achieved=convergence_achieved,
            error=error,
            patches_applied=patches_applied or [],
        )

        return history_record

    def save_run_history(
        self,
        history_record: RunHistoryRecord,
        case_id: int,
    ) -> Optional[Path]:
        """
        Save run history record to disk.

        Args:
            history_record: The history record to save
            case_id: Case ID

        Returns:
            Path to saved file or None if failed
        """
        try:
            store = self._get_artifact_store()
            history_dir = store.base_path / f"case_{case_id}" / "run_history"
            history_dir.mkdir(parents=True, exist_ok=True)

            history_path = history_dir / f"{history_record.history_id}.json"
            history_path.write_text(
                history_record.model_dump_json(indent=2),
                encoding="utf-8",
            )

            logger.info(f"Saved run history: {history_path}")
            return history_path

        except Exception as e:
            logger.warning(f"Failed to save run history: {e}")
            return None

    def get_run_history_for_case(self, case_id: int) -> list[RunHistoryRecord]:
        """
        Get all run history records for a case.

        Args:
            case_id: Case ID

        Returns:
            List of RunHistoryRecord sorted by attempt_number
        """
        history_records = []

        try:
            store = self._get_artifact_store()
            history_dir = store.base_path / f"case_{case_id}" / "run_history"

            if not history_dir.exists():
                return history_records

            for history_file in history_dir.glob("hist_*.json"):
                try:
                    data = json.loads(history_file.read_text(encoding="utf-8"))
                    record = RunHistoryRecord.model_validate(data)
                    history_records.append(record)
                except Exception as e:
                    logger.warning(f"Failed to load history record {history_file}: {e}")

            # Sort by attempt number
            history_records.sort(key=lambda r: r.attempt_number)

        except Exception as e:
            logger.warning(f"Failed to get run history for case {case_id}: {e}")

        return history_records

    def get_run_history_summary(self, case_id: int) -> RunHistoryListResponse:
        """
        Get run history summary for a case.

        Args:
            case_id: Case ID

        Returns:
            RunHistoryListResponse with summary and history
        """
        history = self.get_run_history_for_case(case_id)

        successful = sum(1 for r in history if r.outcome == RunOutcome.SUCCESS)
        failed = len(history) - successful

        last_outcome = history[-1].outcome if history else None

        return RunHistoryListResponse(
            case_id=case_id,
            total_attempts=len(history),
            successful_attempts=successful,
            failed_attempts=failed,
            last_outcome=last_outcome,
            history=history,
        )

    def persist_active_session(self, session_id: str, session_data: dict) -> Optional[Path]:
        """
        Persist active session data to file (for API background tasks).

        Args:
            session_id: Session ID
            session_data: Session data dictionary

        Returns:
            Path to saved file or None if failed
        """
        try:
            store = self._get_artifact_store()
            case_id = session_data.get("case_id", 0)

            active_dir = store.base_path / f"case_{case_id}" / "active_sessions"
            active_dir.mkdir(parents=True, exist_ok=True)

            active_path = active_dir / f"{session_id}.json"
            active_path.write_text(
                json.dumps(session_data, indent=2, default=str),
                encoding="utf-8",
            )

            logger.debug(f"Persisted active session: {active_path}")
            return active_path

        except Exception as e:
            logger.warning(f"Failed to persist active session {session_id}: {e}")
            return None

    def load_active_session(self, case_id: int, session_id: str) -> Optional[dict]:
        """
        Load active session data from file.

        Args:
            case_id: Case ID
            session_id: Session ID

        Returns:
            Session data dictionary or None if not found
        """
        try:
            store = self._get_artifact_store()
            active_path = store.base_path / f"case_{case_id}" / "active_sessions" / f"{session_id}.json"

            if not active_path.exists():
                return None

            return json.loads(active_path.read_text(encoding="utf-8"))

        except Exception as e:
            logger.warning(f"Failed to load active session {session_id}: {e}")
            return None

    def clear_active_session(self, case_id: int, session_id: str) -> bool:
        """
        Clear active session file after completion.

        Args:
            case_id: Case ID
            session_id: Session ID

        Returns:
            True if cleared, False otherwise
        """
        try:
            store = self._get_artifact_store()
            active_path = store.base_path / f"case_{case_id}" / "active_sessions" / f"{session_id}.json"

            if active_path.exists():
                active_path.unlink()
                logger.debug(f"Cleared active session: {session_id}")
                return True

            return False

        except Exception as e:
            logger.warning(f"Failed to clear active session {session_id}: {e}")
            return False

