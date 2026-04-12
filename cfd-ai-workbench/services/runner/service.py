"""Runner Service - OpenFOAM execution orchestration"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, TYPE_CHECKING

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

    def run_preflight(
        self,
        case_id: int,
        case_dir: Path,
        db: Optional["Session"],
        case_status: str,
        physics_plan_path: Optional[Path] = None,
        case_manifest_path: Optional[Path] = None,
        extra_required_files: Optional[list] = None,
    ):
        """
        Run preflight validation before solver execution.

        Args:
            case_id: Case identifier
            case_dir: Path to the OpenFOAM case directory
            db: Database session (optional, used for governance)
            case_status: Current case status string
            physics_plan_path: Optional path to physics_plan.json
            case_manifest_path: Optional path to case_manifest.json
            extra_required_files: Optional list of extra required file paths

        Returns:
            PreflightReport with validation results
        """
        from services.preflight import PreflightService

        gov = get_governance(db, "preflight") if db else None
        service = PreflightService(artifact_store=self._get_artifact_store())
        return service.run_governed(
            case_id=case_id,
            case_status=case_status,
            case_directory=case_dir,
            db=db,
            governance=gov,
            physics_plan_path=physics_plan_path,
            case_manifest_path=case_manifest_path,
            extra_required_files=extra_required_files,
        )

    def run_mesh_validation(
        self,
        case_id: int,
        case_dir: Path,
        db: Optional["Session"],
        case_status: str,
        checkmesh_output: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None,
    ):
        """
        Run mesh validation before solver execution.

        Args:
            case_id: Case identifier
            case_dir: Path to the OpenFOAM case directory
            db: Database session (optional, used for governance)
            case_status: Current case status string
            checkmesh_output: Raw checkMesh stdout/stderr text (optional)
            metrics: Pre-parsed mesh quality dict from RuntimeMonitor.check_mesh_quality() (optional)

        Returns:
            MeshValidationReport with validation results
        """
        from services.mesh_validation import MeshValidationService

        gov = get_governance(db, "mesh_validation") if db else None
        service = MeshValidationService(artifact_store=self._get_artifact_store())
        return service.run_governed(
            case_id=case_id,
            case_status=case_status,
            case_directory=case_dir,
            db=db,
            governance=gov,
            checkmesh_output=checkmesh_output,
            metrics=metrics,
        )

    def run_numerics_validation(
        self,
        case_id: int,
        db: Optional["Session"],
        case_status: str,
        session_id: str,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
    ):
        """
        Run numerics validation after solver execution.

        Args:
            case_id: Case identifier
            db: Database session (optional, used for governance)
            case_status: Current case status string
            session_id: Session identifier for this run
            runtime_status: Runtime status dict from RuntimeMonitor
            residual_summary: Residual summary dict from RuntimeMonitor

        Returns:
            NumericsValidationReport with validation results
        """
        from services.numerics_validation import NumericsValidationService

        gov = get_governance(db, "numerics_validation") if db else None
        service = NumericsValidationService(artifact_store=self._get_artifact_store())
        report = service.run_governed(
            case_id=case_id,
            case_status=case_status,
            session_id=session_id,
            db=db,
            governance=gov,
            runtime_status=runtime_status,
            residual_summary=residual_summary,
        )
        self._trigger_intervention_for_qa_outcome(
            case_id=case_id,
            stage="numerics_validation",
            qa_report=report,
            db=db,
        )
        return report

    def run_physics_validation(
        self,
        case_id: int,
        db: Optional["Session"],
        case_status: str,
        session_id: str,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
        forces_summary: Optional[Dict[str, Any]] = None,
    ):
        """
        Run physics validation after numerics validation passes.

        This is the post-numerics QA gate: numerically valid does not mean physically
        credible. This service checks mass balance, force coefficients, non-physical
        markers, and boundary consistency.

        Args:
            case_id: Case identifier
            db: Database session (optional, used for governance)
            case_status: Current case status string (expected: "numerically_valid")
            session_id: Session identifier for this run
            runtime_status: Runtime status dict from RuntimeMonitor
            residual_summary: Residual summary dict from RuntimeMonitor
            forces_summary: Optional forces/forceCoeffs summary from postprocessor

        Returns:
            PhysicsValidationReport with validation results
        """
        from services.physics_validation import PhysicsValidationService

        gov = get_governance(db, "physics_validation") if db else None
        service = PhysicsValidationService(artifact_store=self._get_artifact_store())
        report = service.run_governed(
            case_id=case_id,
            case_status=case_status,
            session_id=session_id,
            db=db,
            governance=gov,
            runtime_status=runtime_status,
            residual_summary=residual_summary,
            forces_summary=forces_summary,
        )
        self._trigger_intervention_for_qa_outcome(
            case_id=case_id,
            stage="physics_validation",
            qa_report=report,
            db=db,
        )
        return report

    def run_objective_validation(
        self,
        case_id: int,
        db: Optional["Session"],
        case_status: str,
        session_id: str,
        forces_summary: Optional[Dict[str, Any]] = None,
        physics_report: Optional[Dict[str, Any]] = None,
        numerics_report: Optional[Dict[str, Any]] = None,
        objective_specs: Optional[List[Dict[str, Any]]] = None,
    ):
        """
        Run objective validation after physics validation passes.

        This is the post-physics QA gate: physically valid does not mean mission
        complete. This service checks whether the run satisfied its stated engineering
        objectives (e.g., Cd <= 0.02, Cl >= 0.5).

        Routing:
          - All blocking objectives PASS → can_proceed=True → state → reviewed
          - Any blocking objective FAIL → can_proceed=False → state → needs_review
          - Objective spec absent → advisory WARNING (if allow_missing_spec=True)
                                  OR blocking FAIL (if allow_missing_spec=False)

        Args:
            case_id: Case identifier
            db: Database session (optional, used for governance)
            case_status: Current case status string (expected: "physically_valid")
            session_id: Session identifier for this run
            forces_summary: Forces/forceCoeffs summary from RuntimeMonitor
            physics_report: Physics validation report dict (for metric context)
            numerics_report: Numerics validation report dict (for metric context)
            objective_specs: Explicit list of objective specs as dicts

        Returns:
            ObjectiveValidationReport with validation results
        """
        from services.objective_validation import ObjectiveValidationService

        gov = get_governance(db, "objective_validation") if db else None
        service = ObjectiveValidationService(artifact_store=self._get_artifact_store())
        report = service.run_governed(
            case_id=case_id,
            case_status=case_status,
            session_id=session_id,
            db=db,
            governance=gov,
            forces_summary=forces_summary,
            physics_report=physics_report,
            numerics_report=numerics_report,
            objective_specs=objective_specs,
        )
        self._trigger_intervention_for_qa_outcome(
            case_id=case_id,
            stage="objective_validation",
            qa_report=report,
            db=db,
        )
        return report

    def _trigger_intervention_for_qa_outcome(
        self,
        *,
        case_id: int,
        stage: str,
        qa_report: Any,
        db: Optional["Session"],
    ):
        """Trigger advisory intervention only for recoverable QA outcomes that land in needs_review."""
        if db is None or qa_report is None:
            return None

        from services.intervention import InterventionService

        gov = get_governance(db, "intervention")
        service = InterventionService(artifact_store=self._get_artifact_store())
        try:
            bundle = service.trigger_for_qa_outcome(
                case_id=case_id,
                stage=stage,
                qa_report=qa_report,
                db=db,
                governance=gov,
            )
        except Exception:
            logger.warning(
                "Advisory intervention analysis failed for case %s at stage %s; preserving the core QA outcome.",
                case_id,
                stage,
                exc_info=True,
            )
            return None
        if bundle is None:
            return None

        from services.intervention import InterventionPolicyService, RecoveryPlaybookSelector
        from core.domain.models import Case

        case_obj = db.query(Case).filter(Case.id == case_id).first()
        if case_obj is None:
            return bundle

        policy_gov = get_governance(db, "intervention_policy")
        policy_service = InterventionPolicyService(artifact_store=self._get_artifact_store())
        try:
            policy_decision = policy_service.run_governed(
                case_id=case_id,
                project_id=case_obj.project_id,
                stage=stage,
                case_status=case_obj.status,
                db=db,
                governance=policy_gov,
                intervention_bundle=bundle,
            )
        except Exception:
            logger.warning(
                "Advisory intervention policy evaluation failed for case %s at stage %s; preserving the core QA outcome.",
                case_id,
                stage,
                exc_info=True,
            )
            return bundle
        selector_gov = get_governance(db, "recovery_playbook_selector")
        selector = RecoveryPlaybookSelector(artifact_store=self._get_artifact_store())
        try:
            selector.run_governed(
                case_id=case_id,
                project_id=case_obj.project_id,
                stage=stage,
                case_status=case_obj.status,
                db=db,
                governance=selector_gov,
                policy_decision=policy_decision,
            )
        except Exception:
            logger.warning(
                "Advisory recovery playbook selection failed for case %s at stage %s; preserving the core QA outcome.",
                case_id,
                stage,
                exc_info=True,
            )
        return bundle

    def record_operator_approval(
        self,
        *,
        case_id: int,
        db: Optional["Session"],
        stage: str,
        operator_decision: str,
        notes: Optional[str] = None,
        acknowledged_by: Optional[str] = None,
        operator_identity: Optional[Dict[str, Any]] = None,
        acknowledged_at: Optional[datetime] = None,
    ):
        """Record an explicit operator acknowledgement after recovery playbook selection."""
        if db is None:
            raise ValueError("A database session is required to record an operator approval decision.")

        from core.domain.models import Case
        from services.intervention import OperatorApprovalService

        case_obj = db.query(Case).filter(Case.id == case_id).first()
        if case_obj is None:
            raise ValueError(f"Case {case_id} was not found; cannot record operator approval.")

        gov = get_governance(db, "operator_approval")
        service = OperatorApprovalService(artifact_store=self._get_artifact_store())
        return service.run_governed(
            case_id=case_id,
            project_id=case_obj.project_id,
            stage=stage,
            case_status=str(case_obj.status),
            operator_decision=operator_decision,
            notes=notes,
            acknowledged_by=acknowledged_by,
            operator_identity=operator_identity,
            acknowledged_at=acknowledged_at,
            db=db,
            governance=gov,
        )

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
        skip_preflight: bool = False,
        skip_mesh_validation: bool = False,
        mesh_metrics: Optional[Dict[str, Any]] = None,
    ) -> RunSessionRecord:
        """
        Execute OpenFOAM solver on the case directory.

        Args:
            case_id: Case identifier
            case_dir: Path to the OpenFOAM case directory
            db: Database session for governance
            solver_name: Name of the solver (simpleFoam, pimpleFoam)
            run_config: Optional run configuration
            skip_preflight: If True, skip preflight gate (default False = preflight required)
            skip_mesh_validation: If True, skip mesh validation gate (default False = mesh validation required)
            mesh_metrics: Pre-parsed mesh quality dict from RuntimeMonitor.check_mesh_quality().
                          Required if skip_mesh_validation is False.

        Returns:
            RunSessionRecord with execution results

        Raises:
            RuntimeError: If preflight fails and skip_preflight is False
            RuntimeError: If mesh validation fails and skip_mesh_validation is False
            RuntimeError: If case is in NEEDS_REVIEW state (orchestrator-level block)
        """
        from core.domain.enums import CaseStatus, EventType

        run_config = run_config or RunConfig()
        session_id = self._generate_session_id()

        # Orchestrator-level state pre-check: enforce valid pre-solver states.
        # This check explicitly blocks NEEDS_REVIEW and terminal states,
        # and uses a whitelist to allow known pre-solver states to proceed.
        from core.domain.models import Case

        # Whitelist of states that are valid pre-solver checkpoints.
        # These states have passed their respective validation gates
        # (mesh validation, preflight, case generation) and are allowed
        # to proceed to solver execution.
        VALID_PRE_SOLVER_STATES = {
            CaseStatus.READY_TO_RUN,
            CaseStatus.PREFLIGHT_PASSED,
            CaseStatus.MESH_VERIFIED,
            CaseStatus.CASE_GENERATED,
            CaseStatus.GENERATED_WITH_WARNINGS,
        }

        try:
            case_obj = db.query(Case).filter(Case.id == case_id).first()
            current_status_str = str(case_obj.status) if case_obj else CaseStatus.READY_TO_RUN.value
        except Exception:
            current_status_str = CaseStatus.READY_TO_RUN.value

        try:
            current_status = CaseStatus(current_status_str)
        except ValueError:
            current_status = CaseStatus.READY_TO_RUN.value

        # Block NEEDS_REVIEW from proceeding to solver
        if current_status == CaseStatus.NEEDS_REVIEW:
            raise RuntimeError(
                f"Case {case_id} is in NEEDS_REVIEW state. "
                f"Resolve mesh or configuration issues before re-running. "
                f"Solver execution is blocked at the orchestrator level."
            )

        # Block terminal states from proceeding to solver
        if current_status.is_terminal():
            raise RuntimeError(
                f"Case {case_id} is in terminal state '{current_status.value}'. "
                f"Cannot proceed to solver execution."
            )

        # Enforce whitelist of valid pre-solver states
        if current_status not in VALID_PRE_SOLVER_STATES:
            # Fallback: check if state machine allows direct transition to RUNNING
            if not current_status.can_transition_to(CaseStatus.RUNNING):
                raise RuntimeError(
                    f"Case {case_id} is in '{current_status.value}' state, which is not a valid pre-solver state. "
                    f"Valid pre-solver states are: {', '.join(s.value for s in VALID_PRE_SOLVER_STATES)}. "
                    f"Run mesh validation and preflight before solver execution."
                )
            # State can transition to RUNNING but is not in whitelist - allow it
            # (handles states like CASE_GENERATED that have direct RUNNING transition)

        # Preflight gate: ensure runtime readiness before expensive solver execution
        if not skip_preflight:
            try:
                case_obj = db.query(Case).filter(Case.id == case_id).first()
                case_status = case_obj.status if case_obj else CaseStatus.READY_TO_RUN.value
            except Exception:
                case_status = CaseStatus.READY_TO_RUN.value

            preflight_report = self.run_preflight(
                case_id=case_id,
                case_dir=case_dir,
                db=db,
                case_status=case_status,
            )

            if not preflight_report.can_proceed:
                raise RuntimeError(
                    f"Preflight failed for case {case_id}: "
                    f"{preflight_report.blocking_failures} blocking failure(s). "
                    f"Solver execution blocked. Run preflight first to diagnose."
                )

        # Mesh validation gate: ensure mesh quality before expensive solver execution
        if not skip_mesh_validation:
            if mesh_metrics is None:
                logger.warning(
                    f"Mesh validation requested for case {case_id} but no mesh_metrics provided. "
                    f"Skipping mesh validation gate. Provide mesh_metrics or set skip_mesh_validation=True."
                )
            else:
                from core.domain.models import Case

                try:
                    case_obj = db.query(Case).filter(Case.id == case_id).first()
                    case_status = case_obj.status if case_obj else CaseStatus.MESHED.value
                except Exception:
                    case_status = CaseStatus.MESHED.value

                mesh_report = self.run_mesh_validation(
                    case_id=case_id,
                    case_dir=case_dir,
                    db=db,
                    case_status=case_status,
                    metrics=mesh_metrics,
                )

                if not mesh_report.can_proceed:
                    raise RuntimeError(
                        f"Mesh validation failed for case {case_id}: "
                        f"{mesh_report.blocking_failures} blocking failure(s). "
                        f"Solver execution blocked. Review mesh quality and re-run mesh validation."
                    )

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

            # Parse forces and coefficients from log (if forceCoeffs was configured)
            forces_dict = self.monitor.parse_forces_summary(log_content)

            record.runtime_status = runtime_status
            record.residual_summary = residual_summary

            # Store session in memory
            self._sessions[session_id] = record

            # Persist to disk and create artifact records
            if run_config.save_logs_to_artifacts:
                self._persist_session(case_id, session_id, record, result, db)

            # Emit completion event via governance
            if session.status == RunStatus.SUCCESS:
                # Run numerics validation before marking as REVIEWED
                # This is the post-solver QA gate: exit_code=0 != numerically valid
                runtime_status_dict = record.runtime_status.model_dump() if record.runtime_status else {}
                residual_summary_dict = record.residual_summary.model_dump() if record.residual_summary else {}

                numerics_report = self.run_numerics_validation(
                    case_id=case_id,
                    db=db,
                    case_status=CaseStatus.RUNNING.value,
                    session_id=session_id,
                    runtime_status=runtime_status_dict,
                    residual_summary=residual_summary_dict,
                )

                # Transition based on numerics validation result, not just exit_code
                if numerics_report.can_proceed:
                    # Solver succeeded and numerics are sound → numerically_valid
                    # Now run physics validation before final solver completion event
                    physics_report = self.run_physics_validation(
                        case_id=case_id,
                        db=db,
                        case_status=CaseStatus.NUMERICALLY_VALID.value,
                        session_id=session_id,
                        runtime_status=runtime_status_dict,
                        residual_summary=residual_summary_dict,
                        forces_summary=forces_dict,
                    )
                    # Emit solver completion only after physics validation completes
                    gov.emit_completed(
                        case_id=case_id,
                        message=f"{solver_name} completed and passed physics QA",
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
                            "physics_can_proceed": physics_report.can_proceed,
                        },
                    )
                    # Final state: physics validation result governs progression
                    if physics_report.can_proceed:
                        # Physics passed → run objective validation (post-physics gate)
                        physics_report_dict = (
                            physics_report.model_dump()
                            if hasattr(physics_report, "model_dump")
                            else physics_report
                        )
                        numerics_report_dict = (
                            numerics_report.model_dump()
                            if hasattr(numerics_report, "model_dump")
                            else numerics_report
                        )
                        objective_report = self.run_objective_validation(
                            case_id=case_id,
                            db=db,
                            case_status=CaseStatus.PHYSICALLY_VALID.value,
                            session_id=session_id,
                            forces_summary=forces_dict,
                            physics_report=physics_report_dict,
                            numerics_report=numerics_report_dict,
                        )
                        # Emit solver completion event after all QA gates
                        gov.emit_completed(
                            case_id=case_id,
                            message=f"{solver_name} completed and passed all QA gates",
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
                            ]
                            if residual_summary
                            else [],
                            metadata={
                                "session_id": session_id,
                                "iterations": residual_summary.total_iterations
                                if residual_summary
                                else 0,
                                "solver_name": solver_name,
                                "physics_can_proceed": physics_report.can_proceed,
                                "objective_can_proceed": objective_report.can_proceed,
                            },
                        )
                    else:
                        # Physics check failed → needs_review (recoverable)
                        self._update_case_status(case_id, CaseStatus.NEEDS_REVIEW.value, db)
                        # Emit partial completion — solver done but physics failed
                        gov.emit_completed(
                            case_id=case_id,
                            message=f"{solver_name} completed but physics validation failed",
                            artifacts=[
                                {
                                    "artifact_type": ArtifactType.RUN_SESSION,
                                    "content": record,
                                    "relative_path": f"artifacts/runs/{session_id}/run_session.json",
                                },
                            ],
                            metadata={
                                "session_id": session_id,
                                "solver_name": solver_name,
                                "physics_can_proceed": False,
                            },
                        )
                else:
                    # Solver succeeded but numerics check failed → needs_review (recoverable)
                    self._update_case_status(case_id, CaseStatus.NEEDS_REVIEW.value, db)
                    # Emit partial completion — solver done but numerics failed
                    gov.emit_completed(
                        case_id=case_id,
                        message=f"{solver_name} completed but numerics validation failed",
                        artifacts=[
                            {
                                "artifact_type": ArtifactType.RUN_SESSION,
                                "content": record,
                                "relative_path": f"artifacts/runs/{session_id}/run_session.json",
                            },
                        ],
                        metadata={
                            "session_id": session_id,
                            "solver_name": solver_name,
                            "numerics_can_proceed": False,
                        },
                    )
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
        skip_preflight: bool = False,
        skip_mesh_validation: bool = False,
    ) -> dict:
        """
        Execute full run: checkMesh + mesh validation + solver.

        Args:
            skip_preflight: If True, skip preflight gate (default False = preflight required)
            skip_mesh_validation: If True, skip mesh validation gate (default False = mesh validation required)

        Returns dict with checkmesh, mesh_validation, solver records and proceed/blocked status.
        """
        run_config = run_config or RunConfig()

        result: Dict[str, Any] = {
            "checkmesh": None,
            "mesh_validation": None,
            "solver": None,
            "proceeded_to_solver": False,
            "blocked_reason": None,
        }

        # Run checkMesh first
        checkmesh_record = self.run_checkmesh(
            case_id=case_id,
            case_dir=case_dir,
            db=db,
            run_config=run_config,
        )
        result["checkmesh"] = checkmesh_record

        # Extract mesh quality metrics from checkMesh output for validation
        mesh_quality = checkmesh_record.metadata.get("mesh_quality", {})

        # Run mesh validation if not skipped and we have metrics
        if not skip_mesh_validation:
            mesh_validation_record = self.run_mesh_validation(
                case_id=case_id,
                case_dir=case_dir,
                db=db,
                case_status="meshed",
                metrics=mesh_quality,
            )
            result["mesh_validation"] = mesh_validation_record

            # Block solver if mesh validation fails
            if not mesh_validation_record.can_proceed:
                result["blocked_reason"] = (
                    f"Mesh validation failed with {mesh_validation_record.blocking_failures} "
                    f"blocking failures. Solver execution blocked."
                )
                return result

        # Proceed to solver
        result["proceeded_to_solver"] = True
        result["solver"] = self.run_solver(
            case_id=case_id,
            case_dir=case_dir,
            db=db,
            solver_name=solver_name,
            run_config=run_config,
            skip_preflight=skip_preflight,
            skip_mesh_validation=True,  # Already validated above
            mesh_metrics=mesh_quality,
        )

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
