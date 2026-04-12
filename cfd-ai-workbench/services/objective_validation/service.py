"""Objective validation service — validates task-specific engineering objectives."""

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

from .config import ObjectiveValidationConfig
from .schemas import (
    ComparisonOperator,
    ObjectiveCheckResult,
    ObjectiveMetricValue,
    ObjectiveMetrics,
    ObjectiveSpec,
    ObjectiveValidationReport,
    ObjectiveValidationStatus,
    ObjectiveValidationSummary,
    ObjectiveValidationThresholds,
)


class ObjectiveValidationService:
    """
    Validate task-specific business or engineering objectives.

    This is the post-physics gate: a run that is physically valid is not
    necessarily "complete" — it must also satisfy its stated objectives.

    Examples of objectives:
      - Cd <= 0.02 (drag target for aerodynamic case)
      - Cl >= 0.5 (minimum lift for takeoff)
      - mass_flow_inlet >= 1.0 kg/s (required flow rate)
      - Cd_drag <= 0.03 AND max_Cd_drift <= 0.001 (drag + stability)

    This service does NOT define objectives — it validates against objectives
    provided by the caller or found in the physics plan artifact. Objectives
    define WHAT "success" means for this specific mission.

    Routing:
      - All blocking objectives PASS → can_proceed=True
      - Any blocking objective FAIL → can_proceed=False
      - Objective spec absent → can_proceed=False (explicit, auditable)
        OR advisory WARNING if allow_missing_spec=True
    """

    def __init__(
        self,
        config: Optional[ObjectiveValidationConfig] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.config = config or ObjectiveValidationConfig()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for objective QA artifacts."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        case_status: Union[str, None],
        session_id: str,
        db: Optional[Session] = None,
        governance: Any | None = None,
        forces_summary: Optional[Dict[str, Any]] = None,
        physics_report: Optional[Dict[str, Any]] = None,
        numerics_report: Optional[Dict[str, Any]] = None,
        objective_specs: Optional[List[Dict[str, Any]]] = None,
    ) -> ObjectiveValidationReport:
        """Run objective validation with canonical persistence, events, and state progression."""

        gov = governance or (get_governance(db, "objective_validation") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting objective validation for case {case_id}",
                metadata={
                    "session_id": session_id,
                    "forces_summary_provided": forces_summary is not None,
                    "physics_report_provided": physics_report is not None,
                    "numerics_report_provided": numerics_report is not None,
                    "objective_specs_provided": objective_specs is not None,
                },
            )

        try:
            report = self.run(
                case_id=case_id,
                case_status=case_status,
                session_id=session_id,
                forces_summary=forces_summary,
                physics_report=physics_report,
                numerics_report=numerics_report,
                objective_specs=objective_specs,
            )
            report_path = self.artifact_store.get_objective_validation_report_path(case_id)
            report = report.model_copy(
                update={
                    "metadata": {
                        **report.metadata,
                        "artifact_paths": {
                            **report.metadata.get("artifact_paths", {}),
                            "objective_validation_report": str(report_path),
                        },
                    }
                }
            )
            self.artifact_store.save_objective_validation_report(case_id, report)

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
                    message=f"Objective validation execution failed: {exc}",
                    error=exc,
                    metadata={"session_id": session_id},
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        case_status: Union[str, None],
        session_id: str,
        forces_summary: Optional[Dict[str, Any]] = None,
        physics_report: Optional[Dict[str, Any]] = None,
        numerics_report: Optional[Dict[str, Any]] = None,
        objective_specs: Optional[List[Dict[str, Any]]] = None,
    ) -> ObjectiveValidationReport:
        """
        Run objective validation checks.

        Args:
            case_id: Case identifier
            case_status: Current case status string (expected: "physically_valid")
            session_id: Session identifier for this run
            forces_summary: Forces/forceCoeffs summary from RuntimeMonitor.parse_forces_summary()
            physics_report: Physics validation report dict (for metric context)
            numerics_report: Numerics validation report dict (for metric context)
            objective_specs: Explicit list of objective specs as dicts.
                              If None, attempts to extract from physics_report metadata.

        Returns:
            ObjectiveValidationReport with validation verdict and check details
        """
        normalized_status = str(case_status) if case_status else "unknown"
        checks: List[ObjectiveCheckResult] = []

        # Get objective specs
        specs = self._get_objective_specs(objective_specs, physics_report)

        # Extract actual metric values from available inputs
        extracted = self._extract_metrics(forces_summary or {}, physics_report or {})

        # Build objective spec model list for report and checks
        objective_spec_models = [self._dict_to_spec(s) for s in (specs or [])]

        # Run objective checks
        if not objective_spec_models:
            # No objective spec found — explicit verdict required
            severity = "advisory" if self.config.allow_missing_spec else "blocking"
            checks.append(
                ObjectiveCheckResult(
                    check_id="OBJECTIVE-SPEC-FOUND",
                    objective_id="",
                    title="Objective specification presence",
                    status=ObjectiveValidationStatus.WARNING
                    if self.config.allow_missing_spec
                    else ObjectiveValidationStatus.FAILED,
                    message=(
                        "No objective specification provided. "
                        "Cannot determine whether mission objectives were met. "
                        "Treat as advisory — set allow_missing_spec=False to make this blocking."
                    ),
                    details={},
                    severity=severity,
                )
            )
        else:
            # Run each objective spec against extracted metrics
            for spec_model in objective_spec_models:
                checks.append(self._check_objective(spec_model, extracted))

        # Compute summary
        blocking_failures = sum(
            1
            for c in checks
            if c.status == ObjectiveValidationStatus.FAILED and c.severity == "blocking"
        )
        summary = ObjectiveValidationSummary(
            total_checks=len(checks),
            passed=sum(1 for c in checks if c.status == ObjectiveValidationStatus.PASSED),
            warnings=sum(1 for c in checks if c.status == ObjectiveValidationStatus.WARNING),
            failed=sum(1 for c in checks if c.status == ObjectiveValidationStatus.FAILED),
        )

        can_proceed = blocking_failures == 0

        return ObjectiveValidationReport(
            case_id=case_id,
            case_status=normalized_status,
            session_id=session_id,
            can_proceed=can_proceed,
            blocking_failures=blocking_failures,
            summary=summary,
            checks=checks,
            objectives_spec=objective_spec_models,
            extracted_metrics=extracted,
            thresholds=self.config.thresholds,
            missing_objective_spec=len(specs) == 0,
            missing_objective_spec_message=(
                "No objective specification was provided for this case. "
                "Objective validation could not assess whether mission goals were achieved."
                if not specs
                else ""
            ),
        )

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        file_path: Path,
        db: Session,
        metadata: dict[str, Any],
    ) -> Artifact:
        relative_path = f"case_{case_id}/objective_validation/objective_validation_report.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.OBJECTIVE_VALIDATION_REPORT.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.OBJECTIVE_VALIDATION_REPORT.value,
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
        report: ObjectiveValidationReport,
        report_path: Path,
    ) -> None:
        case = db.query(Case).filter(Case.id == case_id).first()
        event_type = (
            EventType.OBJECTIVE_VALIDATION_COMPLETED
            if report.can_proceed
            else EventType.OBJECTIVE_VALIDATION_FAILED
        )
        target_status = (
            CaseStatus.REVIEWED
            if report.can_proceed
            else CaseStatus.NEEDS_REVIEW
        )
        message = (
            "Objective validation passed — mission objectives met and results are ready for review"
            if report.can_proceed
            else (
                f"Objective validation failed with {report.blocking_failures} "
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
    # Spec loading
    # ------------------------------------------------------------------

    def _get_objective_specs(
        self,
        explicit_specs: Optional[List[Dict[str, Any]]],
        physics_report: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Resolve objective specs from explicit config or from artifact metadata."""
        if explicit_specs:
            return explicit_specs

        # Try to extract from physics_report metadata
        if physics_report:
            metadata = physics_report.get("metadata", {})
            objective_specs_from_meta = metadata.get("objective_specs")
            if objective_specs_from_meta:
                return objective_specs_from_meta

        # Try from config
        if self.config.objectives:
            return [s.model_dump() for s in self.config.objectives]

        return []

    def _dict_to_spec(self, d: Dict[str, Any]) -> ObjectiveSpec:
        """Convert a dict to ObjectiveSpec."""
        if isinstance(d, ObjectiveSpec):
            return d
        op = d.get("operator", "le")
        if isinstance(op, str):
            op = ComparisonOperator(op)
        return ObjectiveSpec(
            objective_id=d.get("objective_id", ""),
            title=d.get("title", ""),
            metric_name=d.get("metric_name", ""),
            target_value=d.get("target_value"),
            target_min=d.get("target_min"),
            target_max=d.get("target_max"),
            tolerance=d.get("tolerance"),
            operator=op,
            blocking=d.get("blocking", True),
            weight=d.get("weight", 1.0),
            description=d.get("description", ""),
        )

    # ------------------------------------------------------------------
    # Metric extraction
    # ------------------------------------------------------------------

    def _extract_metrics(
        self,
        forces_summary: Dict[str, Any],
        physics_report: Dict[str, Any],
    ) -> ObjectiveMetrics:
        """Extract objective metric values from available data sources."""
        # Primarily from forces_summary (forceCoeffs output)
        # Also from physics_report non_physical_markers and mass_balance
        metrics = ObjectiveMetrics()

        # Force coefficients
        for field, value in [
            ("Cd", forces_summary.get("Cd")),
            ("Cl", forces_summary.get("Cl")),
            ("Cm", forces_summary.get("Cm")),
            ("Cd_final", forces_summary.get("Cd_final")),
            ("Cl_final", forces_summary.get("Cl_final")),
            ("Cm_final", forces_summary.get("Cm_final")),
            ("mass_flow_inlet", forces_summary.get("mass_flow_inlet")),
            ("mass_flow_outlet", forces_summary.get("mass_flow_outlet")),
            ("inlet_velocity", forces_summary.get("inlet_velocity")),
        ]:
            if value is not None:
                setattr(metrics, field, value)

        # Extract from physics_report mass_balance if available
        mass_balance = physics_report.get("mass_balance") or {}
        if mass_balance:
            metrics.net_mass_flow = mass_balance.get("net_mass_flow_inlet")
            metrics.mass_imbalance_ratio = mass_balance.get("mass_imbalance_ratio")

        # Also try flat keys from forces_summary for mass flow
        for field in ["mass_flow_inlet", "mass_flow_outlet", "net_mass_flow"]:
            if getattr(metrics, field) is None:
                val = forces_summary.get(field)
                if val is not None:
                    setattr(metrics, field, val)

        return metrics

    def _get_metric_value(
        self, metrics: ObjectiveMetrics, metric_name: str
    ) -> Optional[float]:
        """Get a named metric value from ObjectiveMetrics."""
        # Try the requested field first
        val = getattr(metrics, metric_name, None)
        if val is not None:
            return val
        # Fallback: if requesting "Cd" and only "Cd_final" exists, use it
        _final_map = {"Cd": "Cd_final", "Cl": "Cl_final", "Cm": "Cm_final"}
        fallback = _final_map.get(metric_name)
        if fallback:
            return getattr(metrics, fallback, None)
        return None

    # ------------------------------------------------------------------
    # Individual check methods
    # ------------------------------------------------------------------

    def _check_objective(
        self,
        spec: ObjectiveSpec,
        extracted: ObjectiveMetrics,
    ) -> ObjectiveCheckResult:
        """
        Check a single objective against extracted metric values.

        Args:
            spec: The objective specification
            extracted: The extracted metric values

        Returns:
            ObjectiveCheckResult with PASSED, WARNING, or FAILED status
        """
        actual = self._get_metric_value(extracted, spec.metric_name)
        t = self.config.thresholds

        if actual is None:
            # Metric not available — check is inconclusive
            return ObjectiveCheckResult(
                check_id=f"OBJECTIVE-{spec.objective_id}",
                objective_id=spec.objective_id,
                title=spec.title or f"Objective: {spec.metric_name}",
                status=ObjectiveValidationStatus.WARNING,
                message=(
                    f"No value found for metric '{spec.metric_name}' in extracted data. "
                    f"Cannot assess whether objective '{spec.objective_id}' was met."
                ),
                details={
                    "metric_name": spec.metric_name,
                    "target_value": spec.target_value,
                    "operator": spec.operator.value,
                },
                severity="advisory" if spec.blocking else "advisory",
                metric_name=spec.metric_name,
                actual_value=None,
                target_value=spec.target_value,
            )

        # Compute comparison
        passed, deviation = self._compare(actual, spec, t)

        if passed:
            return ObjectiveCheckResult(
                check_id=f"OBJECTIVE-{spec.objective_id}",
                objective_id=spec.objective_id,
                title=spec.title or f"Objective: {spec.metric_name}",
                status=ObjectiveValidationStatus.PASSED,
                message=(
                    f"Objective '{spec.objective_id}' MET: "
                    f"{spec.metric_name}={actual:.6f} "
                    f"{self._op_symbol(spec.operator)} {spec.target_value}"
                ),
                details={
                    "metric_name": spec.metric_name,
                    "actual_value": actual,
                    "target_value": spec.target_value,
                    "operator": spec.operator.value,
                    "deviation": deviation,
                },
                severity="blocking" if spec.blocking else "advisory",
                metric_name=spec.metric_name,
                actual_value=actual,
                target_value=spec.target_value,
                deviation=deviation,
            )
        else:
            return ObjectiveCheckResult(
                check_id=f"OBJECTIVE-{spec.objective_id}",
                objective_id=spec.objective_id,
                title=spec.title or f"Objective: {spec.metric_name}",
                status=ObjectiveValidationStatus.FAILED
                if spec.blocking
                else ObjectiveValidationStatus.WARNING,
                message=(
                    f"Objective '{spec.objective_id}' NOT MET: "
                    f"{spec.metric_name}={actual:.6f} "
                    f"{self._op_symbol(spec.operator)} {spec.target_value} "
                    f"(deviation: {deviation:+.6f})"
                ),
                details={
                    "metric_name": spec.metric_name,
                    "actual_value": actual,
                    "target_value": spec.target_value,
                    "operator": spec.operator.value,
                    "deviation": deviation,
                },
                severity="blocking" if spec.blocking else "advisory",
                metric_name=spec.metric_name,
                actual_value=actual,
                target_value=spec.target_value,
                deviation=deviation,
            )

    def _compare(
        self,
        actual: float,
        spec: ObjectiveSpec,
        thresholds: ObjectiveValidationThresholds,
    ) -> tuple[bool, float]:
        """
        Compare actual value against objective spec.

        Returns:
            Tuple of (passed: bool, deviation: float)
        """
        target = spec.target_value
        if target is None:
            # IN_RANGE operator — target_min and target_max define acceptable range
            if spec.operator == ComparisonOperator.IN_RANGE:
                lo = spec.target_min
                hi = spec.target_max
                if lo is not None and hi is not None:
                    passed = lo <= actual <= hi
                    deviation = max(lo - actual, actual - hi) if actual < lo or actual > hi else 0.0
                    return passed, deviation
            return True, 0.0

        rel_tol = spec.tolerance or thresholds.default_relative_tolerance
        abs_tol = thresholds.default_absolute_tolerance

        deviation = actual - target

        if spec.operator == ComparisonOperator.LE:
            passed = actual <= target * (1 + rel_tol)
        elif spec.operator == ComparisonOperator.GE:
            passed = actual >= target * (1 - rel_tol)
        elif spec.operator == ComparisonOperator.EQ:
            passed = abs(deviation) <= max(abs(target) * rel_tol, abs_tol)
        elif spec.operator == ComparisonOperator.ABS_LT:
            passed = abs(deviation) <= (spec.tolerance or thresholds.convergence_tolerance)
        elif spec.operator == ComparisonOperator.IN_RANGE:
            lo = spec.target_min if spec.target_min is not None else target - abs_tol
            hi = spec.target_max if spec.target_max is not None else target + abs_tol
            passed = lo <= actual <= hi
        else:
            passed = False

        return passed, deviation

    def _op_symbol(self, op: ComparisonOperator) -> str:
        """Human-readable symbol for comparison operator."""
        return {
            ComparisonOperator.LE: "<=",
            ComparisonOperator.GE: ">=",
            ComparisonOperator.EQ: "==",
            ComparisonOperator.ABS_LT: "~",
            ComparisonOperator.IN_RANGE: "∈",
        }.get(op, str(op))
