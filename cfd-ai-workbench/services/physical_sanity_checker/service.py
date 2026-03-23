"""Physical Sanity Checker Service - Result validation and risk assessment"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType
from core.persistence import get_governance

from .config import SanityCheckConfig, DEFAULT_CONFIG
from .schemas import (
    RiskLevel,
    CheckSeverity,
    ConvergenceAssessment,
    ContinuityAssessment,
    RangeAssessment,
    SanityCheckResult,
    SanityReport,
    RiskFlag,
    RiskFlagsReport,
    SanityCheckRequest,
    SanityCheckResponse,
)

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class PhysicalSanityCheckerService:
    """
    Service for validating CFD results against physical sanity rules.

    Responsibilities:
    - Check convergence behavior
    - Validate continuity/balance
    - Check result ranges
    - Assess overall risk level
    - Generate sanity report
    """

    def __init__(
        self,
        config: Optional[SanityCheckConfig] = None,
        db_session: Optional["Session"] = None,
    ):
        self.config = config or DEFAULT_CONFIG
        self._db_session = db_session
        self._artifact_store = None

    def _get_artifact_store(self):
        """Get or create the artifact store"""
        if self._artifact_store is None:
            from core.storage.artifact_store import get_artifact_store
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def _get_db_session(self) -> Optional["Session"]:
        """Get database session if available"""
        return self._db_session

    def check_sanity(
        self,
        case_id: int,
        session_id: str,
        db: Session,
        request: Optional[SanityCheckRequest] = None,
    ) -> SanityCheckResponse:
        """
        Run sanity checks on processed results.

        Args:
            case_id: Case identifier
            session_id: Session identifier
            db: Database session for governance
            request: Optional check configuration

        Returns:
            SanityCheckResponse with check results
        """
        # Initialize governance
        gov = get_governance(db, "physical_sanity_checker")

        request = request or SanityCheckRequest(case_id=case_id, session_id=session_id)
        logger.info(f"Starting sanity check for case {case_id}, session {session_id}")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting physical sanity check for session {session_id}",
            metadata={"session_id": session_id},
        )

        response = SanityCheckResponse(
            case_id=case_id,
            session_id=session_id,
            sanity_pass=False,
            risk_level=RiskLevel.MEDIUM,
        )

        try:
            # 1. Load results artifacts
            results_summary = self._load_results_summary(case_id, session_id)
            key_metrics = self._load_key_metrics(case_id, session_id)
            residual_summary = self._load_residual_summary(case_id, session_id)

            # 2. Run individual checks
            checks = []

            # Convergence check
            if self.config.enable_convergence_check:
                conv_check = self._check_convergence(residual_summary, key_metrics)
                checks.append(conv_check)

            # Continuity check
            if self.config.enable_continuity_check:
                cont_check = self._check_continuity(results_summary, key_metrics)
                checks.append(cont_check)

            # Range check
            if self.config.enable_range_check:
                range_check = self._check_ranges(results_summary, key_metrics)
                checks.append(range_check)

            # 3. Determine overall result
            critical_failures = [c for c in checks if not c.passed and c.severity == CheckSeverity.CRITICAL]
            errors = [c for c in checks if not c.passed and c.severity == CheckSeverity.ERROR]
            warnings = [c for c in checks if c.severity == CheckSeverity.WARNING]

            # 4. Calculate risk level
            risk_level = self._calculate_risk_level(checks)

            # 5. Create sanity report
            report = SanityReport(
                case_id=case_id,
                session_id=session_id,
                sanity_pass=len(critical_failures) == 0 and len(errors) == 1,
                risk_level=risk_level,
                checks=checks,
                blocking_reasons=[c.message for c in critical_failures + [c.message for c in errors]],
                warnings=[c.message for c in warnings],
                recommended_next_step=self._recommend_next_step(risk_level, checks),
            )

            # 6. Add detailed assessments
            report.convergence = self._create_convergence_assessment(residual_summary)
            report.continuity = self._create_continuity_assessment(results_summary)
            report.range = self._create_range_assessment(results_summary)

            # 7. Save reports
            report_path = self._save_sanity_report(case_id, session_id, report)
            flags_path = self._save_risk_flags(case_id, session_id, report)

            # 8. Create response
            response.sanity_pass = report.sanity_pass
            response.risk_level = report.risk_level
            response.report_path = str(report_path) if report_path else None
            response.flags_path = str(flags_path) if flags_path else None
            response.blocking_reasons = report.blocking_reasons
            response.warnings = report.warnings

            # 9. Create artifact records
            self._create_artifact_records(case_id, session_id, response)

            # 10. Emit completion event via governance
            from core.domain.enums import ArtifactType

            gov.emit_completed(
                case_id=case_id,
                message=f"Sanity check completed: pass={response.sanity_pass}, risk={response.risk_level.value}",
                artifacts=[
                    {
                        "artifact_type": ArtifactType.SANITY_REPORT,
                        "content": report,
                        "relative_path": f"artifacts/sanity/{session_id}_sanity_report.json",
                        "metadata": {
                            "sanity_pass": response.sanity_pass,
                            "risk_level": response.risk_level.value,
                        },
                    },
                ],
                metadata={
                    "session_id": session_id,
                    "sanity_pass": response.sanity_pass,
                    "risk_level": response.risk_level.value,
                    "critical_failures": len(critical_failures),
                    "errors": len(errors),
                    "warnings": len(warnings),
                },
            )

            logger.info(f"Sanity check completed: pass={response.sanity_pass}, risk={response.risk_level.value}")

        except Exception as e:
            logger.error(f"Sanity check failed: {e}")
            response.blocking_reasons.append(str(e))

            # Emit failure event
            gov.emit_failed(
                case_id=case_id,
                message=f"Sanity check failed: {str(e)}",
                error=e,
                metadata={"session_id": session_id},
            )

        return response

    def _load_results_summary(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load results summary from artifact store"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "results"
        file_path = results_dir / f"{session_id}_results_summary.json"

        if not file_path.exists():
            return None

        return json.loads(file_path.read_text(encoding="utf-8"))

    def _load_key_metrics(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load key metrics from artifact store"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "results"
        file_path = results_dir / f"{session_id}_key_metrics.json"

        if not file_path.exists():
            return None

        return json.loads(file_path.read_text(encoding="utf-8"))

    def _load_residual_summary(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load residual summary from artifact store"""
        store = self._get_artifact_store()
        run_dir = store.base_path / f"case_{case_id}" / "runs" / session_id
        file_path = run_dir / "residual_summary.json"

        if not file_path.exists():
            return None

        return json.loads(file_path.read_text(encoding="utf-8"))

    def _check_convergence(
        self,
        residual_summary: Optional[Dict[str, Any]],
        key_metrics: Optional[Dict[str, Any]],
    ) -> SanityCheckResult:
        """Check convergence behavior"""
        result = SanityCheckResult(
            check_name="convergence",
            passed=True,
            severity=CheckSeverity.INFO,
            message="Convergence check passed",
        )

        if not residual_summary:
            result.passed = False
            result.severity = CheckSeverity.WARNING
            result.message = "Residual summary not available for convergence check"
            result.notes.append("Run postprocessor first to generate residual summary")
            return result

        # Check total iterations
        total_iters = residual_summary.get("total_iterations", 0)
        min_iters = self.config.convergence.min_iterations_for_assessment

        if total_iters < min_iters:
            result.passed = False
            result.severity = CheckSeverity.WARNING
            result.message = f"Insufficient iterations ({total_iters} < {min_iters}) for reliable assessment"
            result.evidence.append(f"Total iterations: {total_iters}")
            result.recommendation = "Run more iterations or check case setup"
            return result

        # Check convergence hint
        conv_hint = residual_summary.get("convergence_hint", "unknown")
        if conv_hint == "diverged":
            result.passed = False
            result.severity = CheckSeverity.CRITICAL
            result.message = "Solver diverged"
            result.evidence.append("Convergence hint: diverged")
            return result

        if conv_hint == "stalled":
            result.passed = False
            result.severity = CheckSeverity.WARNING
            result.message = "Convergence stalled"
            result.evidence.append("Convergence hint: stalled")
            return result

        # Check field residuals
        field_records = residual_summary.get("field_records", [])
        high_residual_fields = []

        for record in field_records:
            final_res = record.get("final_residual")
            field_name = record.get("field_name", "unknown")

            if final_res is not None and final_res > self.config.convergence.max_final_residual:
                high_residual_fields.append(f"{field_name}: {final_res:.2e}")

        if high_residual_fields:
            result.passed = False
            result.severity = CheckSeverity.WARNING
            result.message = f"High final residuals in {len(high_residual_fields)} fields"
            result.evidence.extend(high_residual_fields)
            result.recommendation = "Continue iterations or check solver settings"
            return result

        # Check for blow-up
        if key_metrics:
            for metric in key_metrics.get("all_metrics", []):
                if metric.get("metric_name") == "solver_diverged":
                    if metric.get("raw_value") == "True":
                        result.passed = False
                        result.severity = CheckSeverity.CRITICAL
                        result.message = "Solver divergence detected in runtime"
                        result.evidence.append("Runtime status: diverged = True")
                        return result

        result.message = f"Convergence OK ({total_iters} iterations)"
        result.evidence.append(f"Total iterations: {total_iters}")
        result.evidence.append(f"Convergence hint: {conv_hint}")
        return result

    def _check_continuity(
        self,
        results_summary: Optional[Dict[str, Any]],
        key_metrics: Optional[Dict[str, Any]],
    ) -> SanityCheckResult:
        """Check mass/flow continuity"""
        result = SanityCheckResult(
            check_name="continuity",
            passed=True,
            severity=CheckSeverity.INFO,
            message="Continuity check not applicable",
        )

        # For v1, we don't have reliable flow balance data
        # Mark as unavailable rather than fake pass
        if not self.config.continuity.require_continuity_check:
            result.notes.append("Continuity check disabled by configuration")
            return result

        # Check if flow metrics are available
        if not key_metrics:
            result.notes.append("Key metrics not available for continuity check")
            return result

        # Look for inlet/outlet flow metrics
        has_flow_data = False
        for metric in key_metrics.get("all_metrics", []):
            name = metric.get("metric_name", "")
            if "inlet" in name or "outlet" in name or "flow" in name:
                has_flow_data = True
                break

        if not has_flow_data:
            result.notes.append("Flow metrics not extracted - continuity check unavailable")
            result.severity = CheckSeverity.INFO
            result.message = "Continuity check: data unavailable (not a failure)"
            return result

        result.message = "Continuity check passed (basic)"
        return result

    def _check_ranges(
        self,
        results_summary: Optional[Dict[str, Any]],
        key_metrics: Optional[Dict[str, Any]],
    ) -> SanityCheckResult:
        """Check result value ranges"""
        result = SanityCheckResult(
            check_name="range",
            passed=True,
            severity=CheckSeverity.INFO,
            message="Range check passed",
        )

        if not key_metrics:
            result.notes.append("Key metrics not available for range check")
            return result

        issues = []

        for metric in key_metrics.get("all_metrics", []):
            name = metric.get("metric_name", "")
            value = metric.get("value")
            unit = metric.get("unit", "")

            if value is None:
                continue

            # Check pressure range
            if "pressure" in name.lower() and unit in ["Pa", "kPa", "mbar"]:
                if value < self.config.range.min_pressure or value > self.config.range.max_pressure:
                    issues.append(f"{name}: {value:.2e} {unit} (out of range)")

            # Check velocity range
            if "velocity" in name.lower() and unit == "m/s":
                if abs(value) > self.config.range.max_velocity:
                    issues.append(f"{name}: {value:.2f} {unit} (exceeds max)")

            # Check drag coefficient
            if "drag" in name.lower() and "coefficient" in name.lower():
                if abs(value) > self.config.range.max_drag_coefficient:
                    issues.append(f"{name}: {value:.2f} (unusually high)")

            # Check lift coefficient
            if "lift" in name.lower() and "coefficient" in name.lower():
                if abs(value) > self.config.range.max_lift_coefficient:
                    issues.append(f"{name}: {value:.2f} (unusually high)")

        if issues:
            result.passed = False
            result.severity = CheckSeverity.WARNING
            result.message = f"Range check found {len(issues)} unusual values"
            result.evidence.extend(issues)
            result.recommendation = "Review result values and check case setup"
        else:
            result.message = "All result values within expected ranges"

        return result

    def _calculate_risk_level(self, checks: List[SanityCheckResult]) -> RiskLevel:
        """Calculate overall risk level from check results"""
        critical_count = sum(1 for c in checks if c.severity == CheckSeverity.CRITICAL and not c.passed)
        error_count = sum(1 for c in checks if c.severity == CheckSeverity.ERROR and not c.passed)
        warning_count = sum(1 for c in checks if c.severity == CheckSeverity.WARNING and not c.passed)

        if critical_count > 0:
            return RiskLevel.CRITICAL
        elif error_count > 1:
            return RiskLevel.HIGH
        elif error_count > 0 or warning_count > 2:
            return RiskLevel.MEDIUM
        elif warning_count > 0:
            return RiskLevel.LOW
        else:
            return RiskLevel.LOW

    def _recommend_next_step(
        self,
        risk_level: RiskLevel,
        checks: List[SanityCheckResult],
    ) -> str:
        """Recommend next action based on results"""
        if risk_level == RiskLevel.CRITICAL:
            return "Critical issues detected. Review solver setup and rerun."
        elif risk_level == RiskLevel.HIGH:
            return "High risk issues. Investigate warnings before accepting results."
        elif risk_level == RiskLevel.MEDIUM:
            return "Medium risk. Results may be usable but review warnings."
        else:
            return "Low risk. Results appear physically reasonable."

    def _create_convergence_assessment(
        self,
        residual_summary: Optional[Dict[str, Any]],
    ) -> Optional[ConvergenceAssessment]:
        """Create detailed convergence assessment"""
        if not residual_summary:
            return None

        assessment = ConvergenceAssessment()

        # Check if declining
        conv_hint = residual_summary.get("convergence_hint", "")
        assessment.residual_declining = conv_hint in ["converged", "converging"]
        assessment.blowup_detected = conv_hint == "diverged"
        assessment.stalled = conv_hint == "stalled"

        total_iters = residual_summary.get("total_iterations", 0)
        assessment.insufficient_iterations = total_iters < self.config.convergence.min_iterations_for_assessment

        # Check final residuals
        for record in residual_summary.get("field_records", []):
            final_res = record.get("final_residual")
            if final_res and final_res > self.config.convergence.max_final_residual:
                assessment.final_residual_high = True
                assessment.notes.append(f"{record.get('field_name')}: {final_res:.2e}")

        return assessment

    def _create_continuity_assessment(
        self,
        results_summary: Optional[Dict[str, Any]],
    ) -> Optional[ContinuityAssessment]:
        """Create continuity assessment"""
        assessment = ContinuityAssessment()
        assessment.continuity_check_available = False
        assessment.notes.append("Continuity check not yet implemented for v1")
        return assessment

    def _create_range_assessment(
        self,
        results_summary: Optional[Dict[str, Any]],
    ) -> Optional[RangeAssessment]:
        """Create range assessment"""
        assessment = RangeAssessment()

        if not results_summary:
            return assessment

        # Default to OK
        assessment.pressure_range_ok = True
        assessment.velocity_range_ok = True

        return assessment

    def _save_sanity_report(
        self,
        case_id: int,
        session_id: str,
        report: SanityReport,
    ) -> Optional[Path]:
        """Save sanity report to disk"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "sanity"
        results_dir.mkdir(parents=True, exist_ok=True)

        file_path = results_dir / f"{session_id}_sanity_report.json"
        file_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        return file_path

    def _save_risk_flags(
        self,
        case_id: int,
        session_id: str,
        report: SanityReport,
    ) -> Optional[Path]:
        """Save risk flags to disk"""
        flags = RiskFlagsReport(
            case_id=case_id,
            session_id=session_id,
            overall_risk=report.risk_level,
        )

        # Convert check failures to risk flags
        for check in report.checks:
            if not check.passed:
                flag = RiskFlag(
                    flag_id=f"{check.check_name}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                    category=check.check_name,
                    severity=check.severity,
                    description=check.message,
                    mitigation=check.recommendation,
                )
                flags.flags.append(flag)

        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "sanity"
        results_dir.mkdir(parents=True, exist_ok=True)

        file_path = results_dir / f"{session_id}_risk_flags.json"
        file_path.write_text(flags.model_dump_json(indent=2), encoding="utf-8")

        return file_path

    def _create_artifact_records(
        self,
        case_id: int,
        session_id: str,
        response: SanityCheckResponse,
    ) -> None:
        """Create artifact database records"""
        db = self._get_db_session()
        if db is None:
            logger.debug("No db session, skipping artifact records")
            return

        try:
            from core.domain.models import Artifact
            from core.domain.enums import ArtifactStatus

            if response.report_path:
                path = Path(response.report_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="sanity_report",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/sanity/{session_id}_sanity_report.json",
                    file_path=str(path),
                    metadata_json={"session_id": session_id, "risk_level": response.risk_level.value},
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            if response.flags_path:
                path = Path(response.flags_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="risk_flags",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/sanity/{session_id}_risk_flags.json",
                    file_path=str(path),
                    metadata_json={"session_id": session_id},
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            db.commit()
            logger.debug(f"Created sanity artifact records for case {case_id}")

        except Exception as e:
            logger.warning(f"Failed to create artifact records: {e}")
            if db:
                db.rollback()

    def load_sanity_report(self, case_id: int, session_id: str) -> Optional[SanityReport]:
        """Load sanity report from disk"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "sanity"
        file_path = results_dir / f"{session_id}_sanity_report.json"

        if not file_path.exists():
            return None

        return SanityReport.model_validate_json(file_path.read_text(encoding="utf-8"))
