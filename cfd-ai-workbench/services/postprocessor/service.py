"""Postprocessor Service - Result extraction and processing with governance."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType
from core.persistence import get_governance

from .config import PostprocessorConfig, DEFAULT_CONFIG
from .schemas import (
    KeyMetric,
    KeyMetricsCollection,
    ResidualOverview,
    ResultsSummary,
    ExtractedTable,
    PostprocessRequest,
    PostprocessResult,
    MetricAvailability,
)

logger = logging.getLogger(__name__)


class PostprocessorService:
    """
    Service for extracting and processing CFD results.

    Responsibilities:
    - Read Step 6 run artifacts
    - Extract key metrics from solver output
    - Generate residual convergence plots
    - Create structured results summary
    - Register artifacts with artifact store
    """

    def __init__(
        self,
        config: Optional[PostprocessorConfig] = None,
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

    def postprocess(
        self,
        case_id: int,
        session_id: str,
        db: Session,
        request: Optional[PostprocessRequest] = None,
    ) -> PostprocessResult:
        """
        Run postprocessing on a completed run session with full governance.

        Args:
            case_id: Case identifier
            session_id: Run session identifier
            db: Database session
            request: Optional postprocessing configuration

        Returns:
            PostprocessResult with extracted metrics and generated artifacts
        """
        # Initialize governance
        from core.persistence import get_governance

        gov = get_governance(db, "postprocessor")
        request = request or PostprocessRequest(case_id=case_id, session_id=session_id)
        logger.info(f"Starting postprocessing for case {case_id}, session {session_id}")

        result = PostprocessResult(
            case_id=case_id,
            session_id=session_id,
            success=False,
        )

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting postprocessing for session {session_id}",
            metadata={"session_id": session_id},
        )

        try:
            # 1. Load run artifacts
            run_session = self._load_run_session(case_id, session_id)
            residual_summary = self._load_residual_summary(case_id, session_id)
            runtime_status = self._load_runtime_status(case_id, session_id)

            if run_session is None:
                result.errors.append("Run session not found")
                gov.emit_failed(
                    case_id=case_id,
                    message="Postprocessing failed: Run session not found",
                )
                return result

            # 2. Extract key metrics
            key_metrics = self._extract_key_metrics(
                case_id=case_id,
                session_id=session_id,
                run_session=run_session,
                residual_summary=residual_summary,
                runtime_status=runtime_status,
            )
            result.key_metrics = key_metrics

            # 3. Generate results summary
            results_summary = self._create_results_summary(
                case_id=case_id,
                session_id=session_id,
                key_metrics=key_metrics,
                run_session=run_session,
                residual_summary=residual_summary,
            )

            # 4. Generate residual plot if requested
            if request.generate_plots:
                plot_path = self._generate_residual_plot(
                    case_id=case_id,
                    session_id=session_id,
                    residual_summary=residual_summary,
                )
                if plot_path:
                    result.residual_plot_path = str(plot_path)

            # 5. Save artifacts
            results_path = self._save_results_summary(case_id, session_id, results_summary)
            metrics_path = self._save_key_metrics(case_id, session_id, key_metrics)

            result.results_summary_path = str(results_path) if results_path else None
            result.key_metrics_path = str(metrics_path) if metrics_path else None

            # 6. Count extracted metrics
            result.metrics_extracted = sum(
                1 for m in key_metrics.all_metrics
                if m.availability != MetricAvailability.UNAVAILABLE
            )
            result.metrics_unavailable = sum(
                1 for m in key_metrics.all_metrics
                if m.availability == MetricAvailability.UNAVAILABLE
            )

            # 7. Emit completion with artifacts
            artifacts_to_register = [
                {
                    "artifact_type": ArtifactType.RESULTS_SUMMARY,
                    "content": results_summary,
                    "relative_path": f"artifacts/results/{session_id}_results_summary.json",
                    "metadata": {"session_id": session_id},
                },
                {
                    "artifact_type": ArtifactType.KEY_METRICS,
                    "content": key_metrics,
                    "relative_path": f"artifacts/results/{session_id}_key_metrics.json",
                    "metadata": {"session_id": session_id, "metrics_count": result.metrics_extracted},
                },
            ]

            if result.residual_plot_path:
                artifacts_to_register.append({
                    "artifact_type": ArtifactType.RESIDUAL_PLOT,
                    "content": {"path": result.residual_plot_path},
                    "relative_path": f"artifacts/results/{session_id}_residual_plot.json",
                })

            gov.emit_completed(
                case_id=case_id,
                message=f"Postprocessing completed: {result.metrics_extracted} metrics extracted",
                artifacts=artifacts_to_register,
                metadata={
                    "session_id": session_id,
                    "metrics_extracted": result.metrics_extracted,
                    "metrics_unavailable": result.metrics_unavailable,
                },
            )

            result.success = True
            logger.info(f"Postprocessing completed: {result.metrics_extracted} metrics extracted")

        except Exception as e:
            logger.error(f"Postprocessing failed: {e}")
            result.errors.append(str(e))
            gov.emit_failed(
                case_id=case_id,
                message=f"Postprocessing failed: {str(e)}",
                error=e,
            )

        return result

    def _load_run_session(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load run session from artifact store"""
        store = self._get_artifact_store()
        try:
            from services.runner.schemas import RunSessionRecord
            return store.load_run_session(case_id, session_id, RunSessionRecord)
        except Exception as e:
            logger.warning(f"Could not load run session: {e}")
            return None

    def _load_residual_summary(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load residual summary from artifact store"""
        store = self._get_artifact_store()
        try:
            from services.runner.schemas import ResidualSummary
            return store.load_residual_summary(case_id, session_id, ResidualSummary)
        except Exception as e:
            logger.warning(f"Could not load residual summary: {e}")
            return None

    def _load_runtime_status(self, case_id: int, session_id: str) -> Optional[Dict[str, Any]]:
        """Load runtime status from artifact store"""
        store = self._get_artifact_store()
        try:
            from services.runner.schemas import RuntimeStatus
            return store.load_runtime_status(case_id, session_id, RuntimeStatus)
        except Exception as e:
            logger.warning(f"Could not load runtime status: {e}")
            return None

    def _extract_key_metrics(
        self,
        case_id: int,
        session_id: str,
        run_session: Dict[str, Any],
        residual_summary: Optional[Dict[str, Any]],
        runtime_status: Optional[Dict[str, Any]],
    ) -> KeyMetricsCollection:
        """Extract key metrics from run artifacts"""
        metrics = KeyMetricsCollection(
            case_id=case_id,
            session_id=session_id,
        )

        # Extract from residual summary
        if residual_summary:
            self._extract_residual_metrics(metrics, residual_summary)

        # Extract from runtime status
        if runtime_status:
            self._extract_runtime_metrics(metrics, runtime_status)

        # Extract from solver logs (if available)
        self._extract_log_metrics(case_id, session_id, metrics)

        return metrics

    def _extract_residual_metrics(
        self,
        metrics: KeyMetricsCollection,
        residual_summary: Dict[str, Any],
    ):
        """Extract metrics from residual summary"""
        # Total iterations
        total_iters = residual_summary.get("total_iterations", 0)
        metrics.add_metric(KeyMetric(
            metric_name="total_iterations",
            value=float(total_iters),
            unit="iterations",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="residual_summary",
        ))

        # Convergence hint
        convergence_hint = residual_summary.get("convergence_hint", "unknown")
        metrics.add_metric(KeyMetric(
            metric_name="convergence_status",
            raw_value=convergence_hint,
            unit="status",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="residual_summary",
            notes=[f"Convergence hint: {convergence_hint}"],
        ))

        # Final residuals by field
        field_records = residual_summary.get("field_records", [])
        for record in field_records:
            field_name = record.get("field_name", "unknown")
            final_res = record.get("final_residual")
            if final_res is not None:
                metrics.add_metric(KeyMetric(
                    metric_name=f"final_residual_{field_name}",
                    value=float(final_res),
                    unit="-",
                    availability=MetricAvailability.AVAILABLE,
                    source_artifact="residual_summary",
                ))

    def _extract_runtime_metrics(
        self,
        metrics: KeyMetricsCollection,
        runtime_status: Dict[str, Any],
    ):
        """Extract metrics from runtime status"""
        # Solver started
        solver_started = runtime_status.get("solver_started", False)
        metrics.add_metric(KeyMetric(
            metric_name="solver_started",
            raw_value=str(solver_started),
            unit="boolean",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="runtime_status",
        ))

        # Diverged
        diverged = runtime_status.get("diverged", False)
        metrics.add_metric(KeyMetric(
            metric_name="solver_diverged",
            raw_value=str(diverged),
            unit="boolean",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="runtime_status",
        ))

        # Last iteration
        last_iter = runtime_status.get("last_observed_iteration")
        if last_iter is not None:
            metrics.add_metric(KeyMetric(
                metric_name="last_observed_iteration",
                value=float(last_iter),
                unit="iteration",
                availability=MetricAvailability.AVAILABLE,
                source_artifact="runtime_status",
            ))

        # Warnings and errors
        warnings = runtime_status.get("warnings", [])
        errors = runtime_status.get("errors", [])
        metrics.add_metric(KeyMetric(
            metric_name="runtime_warnings",
            value=float(len(warnings)),
            unit="count",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="runtime_status",
        ))
        metrics.add_metric(KeyMetric(
            metric_name="runtime_errors",
            value=float(len(errors)),
            unit="count",
            availability=MetricAvailability.AVAILABLE,
            source_artifact="runtime_status",
        ))

    def _extract_log_metrics(self, case_id: int, session_id: str, metrics: KeyMetricsCollection):
        """Extract metrics from solver log files"""
        store = self._get_artifact_store()

        # Try to load stdout log
        try:
            log_content = store.load_log_file(case_id, session_id, "stdout")
            if log_content:
                self._parse_log_for_metrics(log_content, metrics)
        except Exception as e:
            logger.warning(f"Could not load stdout log: {e}")

    def _parse_log_for_metrics(self, log_content: str, metrics: KeyMetricsCollection):
        """Parse solver log for additional metrics"""
        import re

        lines = log_content.split("\n")[-self.config.metric_extraction.max_log_lines_to_parse:]

        # Look for pressure drop (simplified pattern)
        # Pattern: "Pressure drop:" or similar
        for line in lines:
            if "pressure drop" in line.lower():
                match = re.search(r"([\d.eE+-]+)\s*(Pa|mbar|kPa)?", line)
                if match:
                    metrics.add_metric(KeyMetric(
                        metric_name="pressure_drop",
                        value=float(match.group(1).replace(" ", "")),
                        unit=match.group(2) or "Pa",
                        availability=MetricAvailability.AVAILABLE,
                        source_artifact="solver_log",
                        notes=["Extracted from solver log"],
                    ))
                    break

        # Look for drag coefficient (simplified)
        for line in lines:
            if "Cd" in line or "drag" in line.lower():
                match = re.search(r"Cd\s*[=:]?\s*([\d.eE+-]+)", line)
                if match:
                    metrics.add_metric(KeyMetric(
                        metric_name="drag_coefficient",
                        value=float(match.group(1)),
                        unit="-",
                        availability=MetricAvailability.AVAILABLE,
                        source_artifact="solver_log",
                    ))
                    break

    def _create_results_summary(
        self,
        case_id: int,
        session_id: str,
        key_metrics: KeyMetricsCollection,
        run_session: Dict[str, Any],
        residual_summary: Optional[Dict[str, Any]],
    ) -> ResultsSummary:
        """Create a structured results summary"""
        summary = ResultsSummary(
            case_id=case_id,
            session_id=session_id,
        )

        # Extract solver status from run session
        if run_session:
            run_sess = run_session.get("run_session", {})
            summary.solver_status = run_sess.get("status", "unknown")

            # Extract phase
            summary.solver_phase = run_sess.get("phase", "unknown")

        # Extract residual overview
        if residual_summary:
            summary.residual_overview = ResidualOverview(
                total_iterations=residual_summary.get("total_iterations", 0),
                final_residuals={
                    r.get("field_name", "unknown"): r.get("final_residual", 0)
                    for r in residual_summary.get("field_records", [])
                },
            )

        # Set key metrics
        summary.key_metrics = key_metrics

        return summary

    def _generate_residual_plot(
        self,
        case_id: int,
        session_id: str,
        residual_summary: Optional[Dict[str, Any]],
    ) -> Optional[Path]:
        """Generate residual convergence plot"""
        if not residual_summary:
            logger.warning("No residual summary available for plot")
            return None

        try:
            from .plots import ResidualPlotGenerator
            generator = ResidualPlotGenerator(self.config)
            return generator.generate(case_id, session_id, residual_summary)
        except ImportError:
            logger.warning("Matplotlib not available, skipping plot generation")
            return None
        except Exception as e:
            logger.error(f"Failed to generate residual plot: {e}")
            return None

    def _save_results_summary(
        self,
        case_id: int,
        session_id: str,
        summary: ResultsSummary,
    ) -> Optional[Path]:
        """Save results summary to artifact store"""
        store = self._get_artifact_store()

        # Create a results directory
        results_dir = store.base_path / f"case_{case_id}" / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        file_path = results_dir / f"{session_id}_results_summary.json"
        file_path.write_text(summary.model_dump_json(indent=2), encoding="utf-8")

        return file_path

    def _save_key_metrics(
        self,
        case_id: int,
        session_id: str,
        metrics: KeyMetricsCollection,
    ) -> Optional[Path]:
        """Save key metrics to artifact store"""
        store = self._get_artifact_store()

        results_dir = store.base_path / f"case_{case_id}" / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        file_path = results_dir / f"{session_id}_key_metrics.json"
        file_path.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")

        return file_path

    def _create_artifact_records(
        self,
        case_id: int,
        session_id: str,
        result: PostprocessResult,
    ) -> None:
        """Create artifact database records"""
        db = self._get_db_session()
        if db is None:
            logger.debug("No db session, skipping artifact records")
            return

        try:
            from core.domain.models import Artifact
            from core.domain.enums import ArtifactStatus

            # Create results summary artifact
            if result.results_summary_path:
                path = Path(result.results_summary_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="results_summary",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/results/{session_id}_results_summary.json",
                    file_path=str(path),
                    metadata_json={"session_id": session_id},
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            # Create key metrics artifact
            if result.key_metrics_path:
                path = Path(result.key_metrics_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="key_metrics",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/results/{session_id}_key_metrics.json",
                    file_path=str(path),
                    metadata_json={"session_id": session_id},
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            # Create residual plot artifact
            if result.residual_plot_path:
                path = Path(result.residual_plot_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="residual_plot",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/results/{session_id}_residual_plot.png",
                    file_path=str(path),
                    metadata_json={"session_id": session_id},
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            db.commit()
            logger.debug(f"Created artifact records for case {case_id}")

        except Exception as e:
            logger.warning(f"Failed to create artifact records: {e}")
            if db:
                db.rollback()

    def load_results_summary(self, case_id: int, session_id: str) -> Optional[ResultsSummary]:
        """Load results summary from disk"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "results"
        file_path = results_dir / f"{session_id}_results_summary.json"

        if not file_path.exists():
            return None

        return ResultsSummary.model_validate_json(file_path.read_text(encoding="utf-8"))

    def load_key_metrics(self, case_id: int, session_id: str) -> Optional[KeyMetricsCollection]:
        """Load key metrics from disk"""
        store = self._get_artifact_store()
        results_dir = store.base_path / f"case_{case_id}" / "results"
        file_path = results_dir / f"{session_id}_key_metrics.json"

        if not file_path.exists():
            return None

        return KeyMetricsCollection.model_validate_json(file_path.read_text(encoding="utf-8"))
