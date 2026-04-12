"""Runtime mesh validation before solver execution."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence import get_governance
from core.persistence.helpers import EventRecorder
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .config import MeshValidationConfig
from .schemas import (
    MeshCheckResult,
    MeshQualityMetrics,
    MeshQualityThresholds,
    MeshValidationReport,
    MeshValidationStatus,
    MeshValidationSummary,
)


class MeshValidationService:
    """
    Validate mesh quality before solver execution begins.

    This service reads mesh quality data (from checkMesh output or a pre-parsed
    dict) and judges whether the mesh is acceptable for the current mission.
    """

    # Default thresholds if not overridden via config
    DEFAULT_THRESHOLDS = MeshQualityThresholds(
        max_non_orthogonality=70.0,
        max_aspect_ratio=1000.0,
        max_skewness=4.0,
    )

    def __init__(
        self,
        config: Optional[MeshValidationConfig] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.config = config or MeshValidationConfig()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for runner-side mesh QA."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        case_directory: Union[str, Path],
        db: Optional[Session] = None,
        governance: Any | None = None,
        checkmesh_output: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> MeshValidationReport:
        """Run mesh validation with canonical persistence, audit events, and state progression."""

        gov = governance or (get_governance(db, "mesh_validation") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting mesh validation for case {case_id}",
                metadata={
                    "case_directory": str(case_directory),
                    "checkmesh_output_provided": checkmesh_output is not None,
                    "metrics_provided": metrics is not None,
                },
            )

        try:
            report = self.run(
                case_id=case_id,
                case_status=case_status,
                case_directory=str(case_directory),
                checkmesh_output=checkmesh_output,
                metrics=metrics,
            )
            report_path = self.artifact_store.get_mesh_validation_report_path(case_id)
            report = report.model_copy(
                update={
                    "metadata": {
                        **report.metadata,
                        "artifact_paths": {
                            **report.metadata.get("artifact_paths", {}),
                            "mesh_validation_report": str(report_path),
                        },
                    }
                }
            )
            self.artifact_store.save_mesh_validation_report(case_id, report)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    file_path=report_path,
                    db=db,
                    metadata={
                        "can_proceed": report.can_proceed,
                        "blocking_failures": report.blocking_failures,
                        "total_checks": report.summary.total_checks,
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
                    message=f"Mesh validation execution failed: {exc}",
                    error=exc,
                    metadata={"case_directory": str(case_directory)},
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        case_directory: str,
        checkmesh_output: Optional[str] = None,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> MeshValidationReport:
        """
        Run mesh validation checks.

        Accepts either raw checkMesh stdout/stderr text OR a pre-parsed metrics
        dict (e.g., from RuntimeMonitor.check_mesh_quality()).

        Args:
            case_id: Case identifier
            case_status: Current case status string
            case_directory: Path to the OpenFOAM case directory
            checkmesh_output: Raw checkMesh log text
            metrics: Pre-parsed mesh quality dict from RuntimeMonitor.check_mesh_quality()

        Returns:
            MeshValidationReport with validation verdict and check details
        """
        normalized_status = self._normalize_status(case_status)
        checks: List[MeshCheckResult] = []
        warnings: List[str] = []
        recommendations: List[str] = []

        # Parse or use provided metrics
        if metrics is not None:
            parsed_metrics = self._dict_to_metrics(metrics)
        elif checkmesh_output is not None:
            parsed_metrics = self._parse_checkmesh_log(checkmesh_output)
        else:
            parsed_metrics = None

        # Always run checks even if we couldn't parse metrics
        if parsed_metrics is None:
            checks.append(
                MeshCheckResult(
                    check_id="MESH-VALIDATION-PARSE",
                    title="Mesh quality data available",
                    status=MeshValidationStatus.FAILED,
                    message="Neither checkMesh output nor metrics dict was provided.",
                    details={},
                )
            )
            summary = MeshValidationSummary(
                total_checks=len(checks),
                passed=sum(1 for c in checks if c.status == MeshValidationStatus.PASSED),
                warnings=sum(1 for c in checks if c.status == MeshValidationStatus.WARNING),
                failed=sum(1 for c in checks if c.status == MeshValidationStatus.FAILED),
            )
            return MeshValidationReport(
                case_id=case_id,
                case_status=normalized_status,
                can_proceed=False,
                blocking_failures=summary.failed,
                summary=summary,
                checks=checks,
                metrics=None,
                thresholds=self.config.thresholds,
                warnings=warnings,
                recommendations=["Provide checkMesh output or a pre-parsed metrics dict."],
            )

        checks.append(
            MeshCheckResult(
                check_id="MESH-VALIDATION-PARSE",
                title="Mesh quality data available",
                status=MeshValidationStatus.PASSED,
                message="Mesh quality metrics successfully parsed from checkMesh output.",
                details={
                    "mesh_ok": parsed_metrics.mesh_ok,
                    "n_cells": parsed_metrics.n_cells,
                    "n_points": parsed_metrics.n_points,
                },
            )
        )

        # checkMesh OK check
        if parsed_metrics.mesh_ok:
            checks.append(
                MeshCheckResult(
                    check_id="MESH-VALIDATION-OK",
                    title="checkMesh reports Mesh OK",
                    status=MeshValidationStatus.PASSED,
                    message="checkMesh reported 'Mesh OK'.",
                    details={"mesh_ok": True},
                )
            )
        else:
            # mesh_ok=False is a warning unless allow_checkmesh_warning is set
            if self.config.allow_checkmesh_warning:
                status = MeshValidationStatus.WARNING
                msg = "checkMesh did not report 'Mesh OK', but proceeding per config."
                recommendations.append("Review checkMesh output for mesh quality issues before solver run.")
            else:
                status = MeshValidationStatus.FAILED
                msg = "checkMesh did not report 'Mesh OK'. Fix mesh quality issues before proceeding."
                recommendations.append("Re-run meshing with adjusted parameters to achieve Mesh OK.")
            checks.append(
                MeshCheckResult(
                    check_id="MESH-VALIDATION-OK",
                    title="checkMesh reports Mesh OK",
                    status=status,
                    message=msg,
                    details={"mesh_ok": False},
                )
            )

        # Extract errors from checkMesh
        if parsed_metrics.errors:
            checks.append(
                MeshCheckResult(
                    check_id="MESH-VALIDATION-ERRORS",
                    title="No checkMesh errors",
                    status=MeshValidationStatus.FAILED,
                    message=f"checkMesh reported {len(parsed_metrics.errors)} error(s).",
                    details={"errors": parsed_metrics.errors},
                )
            )
        else:
            checks.append(
                MeshCheckResult(
                    check_id="MESH-VALIDATION-ERRORS",
                    title="No checkMesh errors",
                    status=MeshValidationStatus.PASSED,
                    message="No errors found in checkMesh output.",
                    details={},
                )
            )

        # Threshold checks
        checks.extend(self._run_threshold_checks(parsed_metrics))

        # Compute summary
        blocking_failures = sum(
            1 for check in checks if check.status == MeshValidationStatus.FAILED
        )
        summary = MeshValidationSummary(
            total_checks=len(checks),
            passed=sum(1 for check in checks if check.status == MeshValidationStatus.PASSED),
            warnings=sum(1 for check in checks if check.status == MeshValidationStatus.WARNING),
            failed=blocking_failures,
        )

        can_proceed = blocking_failures == 0

        return MeshValidationReport(
            case_id=case_id,
            case_status=normalized_status,
            can_proceed=can_proceed,
            blocking_failures=blocking_failures,
            summary=summary,
            checks=checks,
            metrics=parsed_metrics,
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
        relative_path = f"case_{case_id}/mesh_validation/mesh_validation_report.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.MESH_VALIDATION_REPORT.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.MESH_VALIDATION_REPORT.value,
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
        report: MeshValidationReport,
        report_path: Path,
    ) -> None:
        case = db.query(Case).filter(Case.id == case_id).first()
        event_type = EventType.MESH_VALIDATION_COMPLETED if report.can_proceed else EventType.MESH_VALIDATION_FAILED
        target_status = CaseStatus.MESH_VERIFIED if report.can_proceed else CaseStatus.NEEDS_REVIEW
        message = (
            "Mesh validation passed, case ready for planning"
            if report.can_proceed
            else f"Mesh validation failed with {report.blocking_failures} blocking failures — needs review"
        )
        metadata = {
            "can_proceed": report.can_proceed,
            "blocking_failures": report.blocking_failures,
            "report_path": str(report_path),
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

        recorder = EventRecorder(db)
        recorder.record_event(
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

    def _dict_to_metrics(self, data: Dict[str, Any]) -> MeshQualityMetrics:
        """Convert a pre-parsed dict (from RuntimeMonitor.check_mesh_quality) to MeshQualityMetrics."""
        return MeshQualityMetrics(
            mesh_ok=data.get("mesh_ok", False),
            n_cells=data.get("n_cells"),
            n_points=data.get("n_points"),
            n_faces=data.get("n_faces"),
            max_non_orthogonality=data.get("max_non_orthogonality"),
            max_aspect_ratio=data.get("max_aspect_ratio"),
            max_skewness=data.get("max_skewness"),
            errors=data.get("errors", []),
            warnings=data.get("warnings", []),
        )

    def _parse_checkmesh_log(self, log_text: str) -> MeshQualityMetrics:
        """Parse mesh quality metrics from raw checkMesh log text."""
        result: Dict[str, Any] = {
            "mesh_ok": False,
            "n_cells": None,
            "n_points": None,
            "n_faces": None,
            "max_non_orthogonality": None,
            "max_aspect_ratio": None,
            "max_skewness": None,
            "errors": [],
            "warnings": [],
        }

        if re.search(r"Mesh OK", log_text, re.IGNORECASE):
            result["mesh_ok"] = True

        stats_patterns = {
            "n_cells": r"cells:\s*(\d+)",
            "n_points": r"points:\s*(\d+)",
            "n_faces": r"faces:\s*(\d+)",
            "max_non_orthogonality": r"Mesh non-orthogonality Max:\s*([\d.]+)",
            "max_aspect_ratio": r"Max aspect ratio\s*=\s*([\d.]+)",
            "max_skewness": r"Max skewness\s*=\s*([\d.]+)",
        }

        for key, pattern in stats_patterns.items():
            match = re.search(pattern, log_text, re.IGNORECASE)
            if match:
                value = match.group(1)
                result[key] = float(value) if "." in value else int(value)

        error_matches = re.findall(
            r"FOAM (?:FATAL )?ERROR\s*(.+?)(?:\n|$)",
            log_text,
            re.IGNORECASE,
        )
        result["errors"] = [e.strip() for e in error_matches[:5]]

        warning_matches = re.findall(
            r"\*\*Warning\*\*\s*(.+?)(?:\n|$)",
            log_text,
            re.IGNORECASE,
        )
        result["warnings"] = [w.strip() for w in warning_matches[:5]]

        return MeshQualityMetrics(**result)

    def _run_threshold_checks(
        self, metrics: MeshQualityMetrics
    ) -> List[MeshCheckResult]:
        """Run threshold-based quality checks."""
        checks: List[MeshCheckResult] = []
        thresholds = self.config.thresholds

        # Non-orthogonality check
        if metrics.max_non_orthogonality is not None:
            if metrics.max_non_orthogonality <= thresholds.max_non_orthogonality:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-NONORTHO",
                        title="Max non-orthogonality within threshold",
                        status=MeshValidationStatus.PASSED,
                        message=f"Max non-orthogonality {metrics.max_non_orthogonality:.2f}° is within threshold ({thresholds.max_non_orthogonality}°).",
                        details={"value": metrics.max_non_orthogonality, "threshold": thresholds.max_non_orthogonality},
                    )
                )
            else:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-NONORTHO",
                        title="Max non-orthogonality within threshold",
                        status=MeshValidationStatus.FAILED,
                        message=f"Max non-orthogonality {metrics.max_non_orthogonality:.2f}° exceeds threshold ({thresholds.max_non_orthogonality}°).",
                        details={"value": metrics.max_non_orthogonality, "threshold": thresholds.max_non_orthogonality},
                    )
                )

        # Aspect ratio check
        if metrics.max_aspect_ratio is not None:
            if metrics.max_aspect_ratio <= thresholds.max_aspect_ratio:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-ASPECT",
                        title="Max aspect ratio within threshold",
                        status=MeshValidationStatus.PASSED,
                        message=f"Max aspect ratio {metrics.max_aspect_ratio:.2f} is within threshold ({thresholds.max_aspect_ratio}).",
                        details={"value": metrics.max_aspect_ratio, "threshold": thresholds.max_aspect_ratio},
                    )
                )
            else:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-ASPECT",
                        title="Max aspect ratio within threshold",
                        status=MeshValidationStatus.FAILED,
                        message=f"Max aspect ratio {metrics.max_aspect_ratio:.2f} exceeds threshold ({thresholds.max_aspect_ratio}).",
                        details={"value": metrics.max_aspect_ratio, "threshold": thresholds.max_aspect_ratio},
                    )
                )

        # Skewness check
        if metrics.max_skewness is not None:
            if metrics.max_skewness <= thresholds.max_skewness:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-SKEWNESS",
                        title="Max skewness within threshold",
                        status=MeshValidationStatus.PASSED,
                        message=f"Max skewness {metrics.max_skewness:.2f} is within threshold ({thresholds.max_skewness}).",
                        details={"value": metrics.max_skewness, "threshold": thresholds.max_skewness},
                    )
                )
            else:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-SKEWNESS",
                        title="Max skewness within threshold",
                        status=MeshValidationStatus.FAILED,
                        message=f"Max skewness {metrics.max_skewness:.2f} exceeds threshold ({thresholds.max_skewness}).",
                        details={"value": metrics.max_skewness, "threshold": thresholds.max_skewness},
                    )
                )

        # Cell count checks
        if metrics.n_cells is not None:
            if thresholds.min_cells and metrics.n_cells < thresholds.min_cells:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-CELLCOUNT",
                        title="Cell count within acceptable range",
                        status=MeshValidationStatus.FAILED,
                        message=f"Cell count {metrics.n_cells} is below minimum ({thresholds.min_cells}).",
                        details={"value": metrics.n_cells, "min": thresholds.min_cells},
                    )
                )
            elif thresholds.max_cells and metrics.n_cells > thresholds.max_cells:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-CELLCOUNT",
                        title="Cell count within acceptable range",
                        status=MeshValidationStatus.WARNING,
                        message=f"Cell count {metrics.n_cells} exceeds maximum ({thresholds.max_cells}). Consider coarsening.",
                        details={"value": metrics.n_cells, "max": thresholds.max_cells},
                    )
                )
            else:
                checks.append(
                    MeshCheckResult(
                        check_id="MESH-VALIDATION-CELLCOUNT",
                        title="Cell count within acceptable range",
                        status=MeshValidationStatus.PASSED,
                        message=f"Cell count {metrics.n_cells} is within acceptable range.",
                        details={
                            "value": metrics.n_cells,
                            "min": thresholds.min_cells,
                            "max": thresholds.max_cells,
                        },
                    )
                )

        return checks
