"""Runtime numerics validation before physics/objective validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence import get_governance
from core.persistence.helpers import EventRecorder
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .config import NumericsValidationConfig
from .schemas import (
    ConvergenceMetrics,
    NumericsCheckResult,
    NumericsQualityThresholds,
    NumericsValidationReport,
    NumericsValidationStatus,
    NumericsValidationSummary,
    ResidualMetrics,
    RuntimeSignalMetrics,
)


class NumericsValidationService:
    """
    Validate solver numerical behavior before physics/objective validation.

    This service reads runtime status and residual data (from solver execution)
    and judges whether the solver behaved numerically well enough to warrant
    physics-level validation.
    """

    def __init__(
        self,
        config: Optional[NumericsValidationConfig] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.config = config or NumericsValidationConfig()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for runner-side numerics QA."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        session_id: str,
        db: Optional[Session] = None,
        governance: Any | None = None,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
    ) -> NumericsValidationReport:
        """Run numerics validation with canonical persistence, audit events, and state progression."""

        gov = governance or (get_governance(db, "numerics_validation") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting numerics validation for case {case_id}",
                metadata={
                    "session_id": session_id,
                    "runtime_status_provided": runtime_status is not None,
                    "residual_summary_provided": residual_summary is not None,
                },
            )

        try:
            report = self.run(
                case_id=case_id,
                case_status=case_status,
                session_id=session_id,
                runtime_status=runtime_status,
                residual_summary=residual_summary,
            )
            report_path = self.artifact_store.get_numerics_validation_report_path(case_id)
            report = report.model_copy(
                update={
                    "metadata": {
                        **report.metadata,
                        "artifact_paths": {
                            **report.metadata.get("artifact_paths", {}),
                            "numerics_validation_report": str(report_path),
                        },
                    }
                }
            )
            self.artifact_store.save_numerics_validation_report(case_id, report)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    file_path=report_path,
                    db=db,
                    metadata={
                        "can_proceed": report.can_proceed,
                        "blocking_failures": report.blocking_failures,
                        "total_checks": report.summary.total_checks,
                        "session_id": report.session_id,
                    },
                )
                self._record_outcome(
                    case_id=case_id,
                    db=db,
                    report=report,
                    report_path=report_path,
                )

            return report
        except Exception as exc:
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Numerics validation execution failed: {exc}",
                    error=exc,
                    metadata={"session_id": session_id},
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        session_id: str,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
    ) -> NumericsValidationReport:
        """
        Run numerics validation checks.

        Accepts either raw dicts (from RuntimeMonitor.analyze_log output) or
        pre-typed model instances.

        Args:
            case_id: Case identifier
            case_status: Current case status string
            session_id: Session identifier for this run
            runtime_status: Runtime status dict from RuntimeMonitor
            residual_summary: Residual summary dict from RuntimeMonitor

        Returns:
            NumericsValidationReport with validation verdict and check details
        """
        normalized_status = self._normalize_status(case_status)
        checks: List[NumericsCheckResult] = []
        warnings: List[str] = []
        recommendations: List[str] = []

        # Parse metrics from dicts
        conv_metrics = self._dict_to_convergence_metrics(residual_summary or {})
        runtime_metrics = self._dict_to_runtime_metrics(runtime_status or {})
        residual_fields = self._dict_to_residual_fields(residual_summary or {})

        # Solver startup check
        checks.append(self._check_solver_started(runtime_metrics))

        # Solver completion check
        checks.append(self._check_solver_completed(runtime_metrics))

        # Divergence check
        checks.append(self._check_divergence(runtime_metrics))

        # Timeout check
        checks.append(self._check_timeout(runtime_metrics))

        # Convergence checks
        checks.extend(self._run_convergence_checks(conv_metrics, residual_fields))

        # Threshold checks
        checks.extend(self._run_threshold_checks(residual_fields))

        # Compute summary
        blocking_failures = sum(
            1 for check in checks if check.status == NumericsValidationStatus.FAILED
        )
        summary = NumericsValidationSummary(
            total_checks=len(checks),
            passed=sum(1 for check in checks if check.status == NumericsValidationStatus.PASSED),
            warnings=sum(1 for check in checks if check.status == NumericsValidationStatus.WARNING),
            failed=blocking_failures,
        )

        can_proceed = blocking_failures == 0

        return NumericsValidationReport(
            case_id=case_id,
            case_status=normalized_status,
            session_id=session_id,
            can_proceed=can_proceed,
            blocking_failures=blocking_failures,
            summary=summary,
            checks=checks,
            convergence_metrics=conv_metrics,
            runtime_metrics=runtime_metrics,
            residual_fields=residual_fields,
            thresholds=self.config.thresholds,
            warnings=warnings,
            recommendations=recommendations,
        )

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        file_path: Path,
        db: Session,
        metadata: dict[str, Any],
    ) -> Artifact:
        relative_path = f"case_{case_id}/numerics_validation/numerics_validation_report.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.NUMERICS_VALIDATION_REPORT.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.NUMERICS_VALIDATION_REPORT.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = metadata
        artifact.size_bytes = file_path.stat().st_size if file_path.exists() else None
        db.add(artifact)
        db.flush()
        return artifact

    def _record_outcome(
        self,
        *,
        case_id: int,
        db: Session,
        report: NumericsValidationReport,
        report_path: Path,
    ) -> None:
        case = db.query(Case).filter(Case.id == case_id).first()
        event_type = (
            EventType.NUMERICS_VALIDATION_COMPLETED
            if report.can_proceed
            else EventType.NUMERICS_VALIDATION_FAILED
        )
        target_status = (
            CaseStatus.NUMERICALLY_VALID
            if report.can_proceed
            else CaseStatus.NEEDS_REVIEW
        )
        message = (
            "Numerics validation passed, case ready for physics validation"
            if report.can_proceed
            else (
                f"Numerics validation failed with {report.blocking_failures} "
                "blocking failures — needs review"
            )
        )
        metadata = {
            "can_proceed": report.can_proceed,
            "blocking_failures": report.blocking_failures,
            "report_path": str(report_path),
            "session_id": report.session_id,
        }

        if isinstance(case, Case):
            current_status = case.get_status()
            if current_status == target_status:
                EventRecorder(db).record_event(
                    case_id=case_id,
                    event_type=event_type,
                    message=message,
                    metadata=metadata,
                )
                db.commit()
                return

            if current_status.can_transition_to(target_status):
                CaseStateMachine(db).transition(
                    case=case,
                    new_status=target_status,
                    message=message,
                    event_type=event_type,
                    metadata=metadata,
                )
                return

            EventRecorder(db).record_event(
                case_id=case_id,
                event_type=event_type,
                message=message,
                from_status=current_status,
                to_status=target_status,
                metadata={**metadata, "state_transition_skipped": True},
            )
            db.commit()
            return

        if case is not None:
            case.status = target_status.value

        EventRecorder(db).record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={**metadata, "transition_mode": "direct_assignment_fallback"},
        )
        db.commit()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _normalize_status(self, case_status: Union[str, CaseStatus]) -> str:
        if isinstance(case_status, CaseStatus):
            return case_status.value
        return str(case_status)

    def _dict_to_convergence_metrics(self, data: Dict[str, Any]) -> ConvergenceMetrics:
        """Convert residual summary dict to ConvergenceMetrics."""
        field_records = data.get("field_records", [])
        fields_converged = [
            f["field_name"] for f in field_records
            if f.get("converged", False)
        ]
        fields_not_converged = [
            f["field_name"] for f in field_records
            if not f.get("converged", False)
        ]
        return ConvergenceMetrics(
            convergence_hint=data.get("convergence_hint", "unknown"),
            all_fields_converged=data.get("all_fields_converged", False),
            total_iterations=data.get("total_iterations", 0),
            total_time_steps=data.get("total_time_steps", 0),
            fields_converged=fields_converged,
            fields_not_converged=fields_not_converged,
        )

    def _dict_to_runtime_metrics(self, data: Dict[str, Any]) -> RuntimeSignalMetrics:
        """Convert runtime status dict to RuntimeSignalMetrics."""
        return RuntimeSignalMetrics(
            solver_started=data.get("solver_started", False),
            solver_completed=data.get("solver_completed", False),
            diverged=data.get("diverged", False),
            timeout_occurred=data.get("timeout_occurred", False),
            interrupted=data.get("interrupted", False),
            startup_status=data.get("startup_status", "unknown"),
            startup_messages=data.get("startup_messages", []),
            errors=data.get("errors", []),
            warnings=data.get("warnings", []),
        )

    def _dict_to_residual_fields(self, data: Dict[str, Any]) -> List[ResidualMetrics]:
        """Convert field records list to ResidualMetrics list."""
        result: List[ResidualMetrics] = []
        for f in data.get("field_records", []):
            result.append(
                ResidualMetrics(
                    field_name=f.get("field_name", "unknown"),
                    initial_residual=f.get("initial_residual"),
                    final_residual=f.get("final_residual"),
                    latest_residual=f.get("latest_residual"),
                    min_residual=f.get("min_residual"),
                    max_residual=f.get("max_residual"),
                    iteration_count=f.get("iteration_count", 0),
                    converged=f.get("converged", False),
                )
            )
        return result

    def _check_solver_started(self, metrics: RuntimeSignalMetrics) -> NumericsCheckResult:
        """Check if solver actually started."""
        if metrics.solver_started:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-START",
                title="Solver started successfully",
                status=NumericsValidationStatus.PASSED,
                message="OpenFOAM solver started and produced output.",
                details={"solver_started": True},
            )
        else:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-START",
                title="Solver started successfully",
                status=NumericsValidationStatus.FAILED,
                message="Solver did not produce recognizable startup output.",
                details={"solver_started": False},
            )

    def _check_solver_completed(self, metrics: RuntimeSignalMetrics) -> NumericsCheckResult:
        """Check if solver completed (finished all iterations)."""
        if metrics.solver_completed:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-COMPLETION",
                title="Solver completed all iterations",
                status=NumericsValidationStatus.PASSED,
                message="Solver completed execution without being stopped early.",
                details={"solver_completed": True},
            )
        elif metrics.interrupted:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-COMPLETION",
                title="Solver completed all iterations",
                status=NumericsValidationStatus.FAILED,
                message="Solver execution was interrupted.",
                details={"solver_completed": False, "interrupted": True},
            )
        else:
            # Solver did not complete — this is a warning unless divergence occurred
            status = NumericsValidationStatus.WARNING
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-COMPLETION",
                title="Solver completed all iterations",
                status=status,
                message="Solver did not reach normal completion. Review residual trends.",
                details={"solver_completed": False, "interrupted": False},
            )

    def _check_divergence(self, metrics: RuntimeSignalMetrics) -> NumericsCheckResult:
        """Check for divergence signals."""
        if not metrics.diverged:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-DIVERGENCE",
                title="No divergence detected",
                status=NumericsValidationStatus.PASSED,
                message="No divergence signals found in solver output.",
                details={"diverged": False},
            )

        if self.config.allow_recovered_divergence and metrics.solver_completed:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-DIVERGENCE",
                title="No divergence detected",
                status=NumericsValidationStatus.WARNING,
                message="Divergence was detected but solver recovered and completed.",
                details={"diverged": True, "recovered": True},
            )

        return NumericsCheckResult(
            check_id="NUMERICS-VALIDATION-DIVERGENCE",
            title="No divergence detected",
            status=NumericsValidationStatus.FAILED,
            message=f"Divergence detected: {'; '.join(metrics.errors[:3])}",
            details={"diverged": True, "errors": metrics.errors},
        )

    def _check_timeout(self, metrics: RuntimeSignalMetrics) -> NumericsCheckResult:
        """Check for timeout."""
        if not metrics.timeout_occurred:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-TIMEOUT",
                title="No timeout occurred",
                status=NumericsValidationStatus.PASSED,
                message="Solver did not time out.",
                details={"timeout_occurred": False},
            )
        else:
            return NumericsCheckResult(
                check_id="NUMERICS-VALIDATION-TIMEOUT",
                title="No timeout occurred",
                status=NumericsValidationStatus.FAILED,
                message="Solver execution timed out.",
                details={"timeout_occurred": True},
            )

    def _run_convergence_checks(
        self,
        conv: ConvergenceMetrics,
        fields: List[ResidualMetrics],
    ) -> List[NumericsCheckResult]:
        """Run convergence-related checks."""
        checks: List[NumericsCheckResult] = []

        # Overall convergence hint check
        if conv.convergence_hint == "converged":
            checks.append(
                NumericsCheckResult(
                    check_id="NUMERICS-VALIDATION-CONVERGENCE-HINT",
                    title="Convergence hint",
                    status=NumericsValidationStatus.PASSED,
                    message="Residual trends indicate convergence.",
                    details={"convergence_hint": conv.convergence_hint},
                )
            )
        elif conv.convergence_hint == "converging":
            if self.config.allow_partial_convergence:
                checks.append(
                    NumericsCheckResult(
                        check_id="NUMERICS-VALIDATION-CONVERGENCE-HINT",
                        title="Convergence hint",
                        status=NumericsValidationStatus.WARNING,
                        message="Solver is converging but may not have fully converged.",
                        details={"convergence_hint": conv.convergence_hint},
                    )
                )
            else:
                checks.append(
                    NumericsCheckResult(
                        check_id="NUMERICS-VALIDATION-CONVERGENCE-HINT",
                        title="Convergence hint",
                        status=NumericsValidationStatus.FAILED,
                        message="Solver is still converging. Run more iterations or adjust thresholds.",
                        details={"convergence_hint": conv.convergence_hint},
                    )
                )
        elif conv.convergence_hint == "diverging":
            checks.append(
                NumericsCheckResult(
                    check_id="NUMERICS-VALIDATION-CONVERGENCE-HINT",
                    title="Convergence hint",
                    status=NumericsValidationStatus.FAILED,
                    message="Solver residuals are diverging.",
                    details={"convergence_hint": conv.convergence_hint},
                )
            )
        else:
            checks.append(
                NumericsCheckResult(
                    check_id="NUMERICS-VALIDATION-CONVERGENCE-HINT",
                    title="Convergence hint",
                    status=NumericsValidationStatus.WARNING,
                    message="Could not assess convergence from residuals.",
                    details={"convergence_hint": conv.convergence_hint},
                )
            )

        # Per-field convergence check
        if fields:
            all_converged = all(f.converged for f in fields)
            if all_converged:
                checks.append(
                    NumericsCheckResult(
                        check_id="NUMERICS-VALIDATION-FIELD-CONVERGENCE",
                        title="All fields converged",
                        status=NumericsValidationStatus.PASSED,
                        message=f"All {len(fields)} fields reached convergence criterion.",
                        details={"converged_fields": [f.field_name for f in fields]},
                    )
                )
            else:
                not_converged = [f.field_name for f in fields if not f.converged]
                if self.config.allow_partial_convergence:
                    checks.append(
                        NumericsCheckResult(
                            check_id="NUMERICS-VALIDATION-FIELD-CONVERGENCE",
                            title="All fields converged",
                            status=NumericsValidationStatus.WARNING,
                            message=f"{len(not_converged)} field(s) did not fully converge: {', '.join(not_converged)}",
                            details={
                                "converged_fields": [f.field_name for f in fields if f.converged],
                                "not_converged_fields": not_converged,
                            },
                        )
                    )
                else:
                    checks.append(
                        NumericsCheckResult(
                            check_id="NUMERICS-VALIDATION-FIELD-CONVERGENCE",
                            title="All fields converged",
                            status=NumericsValidationStatus.FAILED,
                            message=f"{len(not_converged)} field(s) did not converge: {', '.join(not_converged)}",
                            details={
                                "converged_fields": [f.field_name for f in fields if f.converged],
                                "not_converged_fields": not_converged,
                            },
                        )
                    )

        return checks

    def _run_threshold_checks(self, fields: List[ResidualMetrics]) -> List[NumericsCheckResult]:
        """Run threshold-based residual quality checks."""
        checks: List[NumericsCheckResult] = []
        thresholds = self.config.thresholds

        for field in fields:
            # Initial residual check
            if field.initial_residual is not None:
                if field.initial_residual > thresholds.max_initial_residual:
                    checks.append(
                        NumericsCheckResult(
                            check_id=f"NUMERICS-VALIDATION-INITIAL-{field.field_name.upper()}",
                            title=f"Initial residual for {field.field_name}",
                            status=NumericsValidationStatus.FAILED,
                            message=f"Initial residual {field.initial_residual:.3e} exceeds max {thresholds.max_initial_residual:.3e}",
                            details={"field": field.field_name, "value": field.initial_residual},
                        )
                    )

                # Final residual check
                if field.final_residual is not None:
                    if field.final_residual <= thresholds.max_final_residual:
                        checks.append(
                            NumericsCheckResult(
                                check_id=f"NUMERICS-VALIDATION-FINAL-{field.field_name.upper()}",
                                title=f"Final residual for {field.field_name}",
                                status=NumericsValidationStatus.PASSED,
                                message=f"Final residual {field.final_residual:.3e} within threshold ({thresholds.max_final_residual:.3e})",
                                details={"field": field.field_name, "value": field.final_residual},
                            )
                        )
                    elif field.final_residual <= thresholds.warn_final_residual:
                        checks.append(
                            NumericsCheckResult(
                                check_id=f"NUMERICS-VALIDATION-FINAL-{field.field_name.upper()}",
                                title=f"Final residual for {field.field_name}",
                                status=NumericsValidationStatus.WARNING,
                                message=f"Final residual {field.final_residual:.3e} above threshold but below warning level ({thresholds.warn_final_residual:.3e})",
                                details={"field": field.field_name, "value": field.final_residual},
                            )
                        )
                    else:
                        checks.append(
                            NumericsCheckResult(
                                check_id=f"NUMERICS-VALIDATION-FINAL-{field.field_name.upper()}",
                                title=f"Final residual for {field.field_name}",
                                status=NumericsValidationStatus.FAILED,
                                message=f"Final residual {field.final_residual:.3e} exceeds threshold ({thresholds.max_final_residual:.3e})",
                                details={"field": field.field_name, "value": field.final_residual},
                            )
                        )

        return checks
