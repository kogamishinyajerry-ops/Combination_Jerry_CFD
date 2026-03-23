"""
CAD Quality Gate service.

This module provides the main service for running CAD quality checks.
It orchestrates detector execution and produces structured reports.
"""

from pathlib import Path
from datetime import datetime
from typing import Optional, Any

from sqlalchemy.orm import Session

from core.domain.models import Case, Artifact, CaseEvent
from core.domain.enums import ArtifactType, EventType, CaseStatus
from core.orchestrator.state_machine import CaseStateMachine
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger
from core.persistence import get_governance

from .schemas import (
    QualityReport,
    QualitySummary,
    DetectorResult,
    DetectorConfig,
    QualityGateConfig,
    IssueSeverity,
)
from .detectors import DetectorRegistry, DetectorContext
from .reporters import JSONReporter


logger = get_logger(__name__)


class CadQualityGateService:
    """
    Main service for CAD quality checking.

    This service:
    1. Loads the CAD file
    2. Runs all configured detectors
    3. Aggregates results
    4. Makes a gate decision
    5. Saves the report as an artifact
    6. Updates case status
    """

    def __init__(self, db: Session, config: Optional[QualityGateConfig] = None):
        """
        Initialize the quality gate service.

        Args:
            db: Database session
            config: Optional configuration (uses defaults if not provided)
        """
        self.db = db
        self.config = config or QualityGateConfig()
        self.path_manager = get_path_manager()
        self.logger = logger

    def run_quality_check(self, case_id: int) -> QualityReport:
        """
        Run the complete quality gate on a case.

        Args:
            case_id: ID of the case to check

        Returns:
            Complete quality report

        Raises:
            ValueError: If case not found or invalid
            RuntimeError: If quality check fails
        """
        # Initialize governance
        gov = get_governance(self.db, "cad_quality_gate")

        # Get case
        case = self.db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        # Validate case state
        if not case.input_file_path:
            raise ValueError(f"Case {case_id} has no input file")

        self.logger.info(f"Starting quality check for case {case_id}")

        # Emit start event via governance
        gov.emit_started(
            case_id=case_id,
            message=f"Starting CAD quality check for {case.input_file_path}",
            metadata={"input_path": case.input_file_path},
        )

        try:
            # Load geometry
            shape, geometry_stats = self._load_geometry(case.input_file_path)

            # Create detector context
            context = DetectorContext(
                shape=shape,
                case_id=case_id,
                input_file_path=case.input_file_path,
                config=DetectorConfig(),  # Default config for individual detectors
                geometry_stats=geometry_stats,
            )

            # Run all detectors
            detector_results = self._run_detectors(context)

            # Add detector results to context for fluid_domain_gate
            context.geometry_stats["detector_results"] = detector_results

            # Re-run fluid domain gate with full context
            fluid_gate = DetectorRegistry.create(
                "fluid_domain_gate",
                self.config.detectors.get("fluid_domain_gate", DetectorConfig())
            )
            gate_result = fluid_gate.execute(context)
            detector_results["fluid_domain_gate"] = gate_result

            # Aggregate issues
            all_issues = self._aggregate_issues(detector_results)

            # Build summary
            summary = self._build_summary(all_issues, detector_results)

            # Make gate decision
            gate_passed, gate_reason = self._make_gate_decision(summary, detector_results)

            # Create report
            report = QualityReport(
                case_id=case_id,
                input_file_name=case.input_file_name or "unknown",
                analyzed_at=datetime.utcnow(),
                detectors_run=list(detector_results.keys()),
                detector_results=detector_results,
                summary=summary,
                issues=all_issues,
                gate_passed=gate_passed,
                gate_decision_reason=gate_reason,
            )

            # Save report
            self._save_report(case, report)

            # Update case status
            self._update_case_status(case, report)

            self.logger.info(
                f"Quality check complete for case {case_id}: "
                f"{len(all_issues)} issues, gate_passed={gate_passed}"
            )

            # Emit completion event via governance
            gov.emit_completed(
                case_id=case_id,
                message=f"CAD quality check complete: {len(all_issues)} issues found, gate_passed={gate_passed}",
                artifacts=[{
                    "artifact_type": ArtifactType.QUALITY_REPORT,
                    "content": report,
                    "relative_path": "cad/quality_report.json",
                    "metadata": {
                        "gate_passed": gate_passed,
                        "total_issues": len(all_issues),
                        "readiness": summary.readiness,
                    },
                }],
                metadata={
                    "gate_passed": gate_passed,
                    "readiness": summary.readiness,
                    "issue_counts": {
                        "total": summary.total_issues,
                        "fatal": summary.fatal_count,
                        "error": summary.error_count,
                        "warning": summary.warning_count,
                    },
                },
            )

            return report

        except Exception as e:
            self.logger.error(f"Quality check failed for case {case_id}: {e}")

            # Emit failure event via governance
            gov.emit_failed(
                case_id=case_id,
                message=f"CAD quality check failed: {str(e)}",
                error=e,
                metadata={"input_path": case.input_file_path if case else None},
            )

            # Transition to failed on catastrophic error
            state_machine = CaseStateMachine(self.db)
            state_machine.transition_to_failed(
                case,
                failure_reason=f"Quality check failed: {str(e)}",
            )

            raise

    def _load_geometry(self, file_path: str) -> tuple[Any, dict]:
        """
        Load CAD geometry from file.

        Args:
            file_path: Path to CAD file

        Returns:
            Tuple of (shape, geometry_stats)
        """
        try:
            from adapters.occ.loader import load_shape
            from adapters.occ.topology import GeometryAnalyzer

            shape = load_shape(file_path)

            # Analyze geometry
            analyzer = GeometryAnalyzer(shape)
            stats = analyzer.get_basic_stats()

            self.logger.info(f"Loaded geometry from {file_path}: {stats}")

            return shape, stats

        except ImportError:
            raise RuntimeError(
                "OpenCASCADE (pythonocc-core) is required for CAD quality checking. "
                "Install it with: pip install pythonocc-core"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to load geometry from {file_path}: {e}")

    def _run_detectors(self, context: DetectorContext) -> dict[str, DetectorResult]:
        """
        Run all configured detectors.

        Args:
            context: Detection context

        Returns:
            Dictionary of detector results by name
        """
        results = {}

        for detector_name, detector_config in self.config.detectors.items():
            if not detector_config.enabled:
                self.logger.info(f"Skipping disabled detector: {detector_name}")
                continue

            try:
                detector = DetectorRegistry.create(detector_name, detector_config)
                result = detector.execute(context)
                results[detector_name] = result

                self.logger.info(
                    f"Detector {detector_name}: {len(result.issues_found)} issues, "
                    f"success={result.success}"
                )

            except Exception as e:
                self.logger.error(f"Detector {detector_name} failed: {e}")
                # Create failed result
                results[detector_name] = DetectorResult(
                    detector_name=detector_name,
                    detector_version="1.0.0",
                    success=False,
                    error_message=str(e),
                    issues_found=[],
                )

        return results

    def _aggregate_issues(
        self, detector_results: dict[str, DetectorResult]
    ) -> list:
        """
        Aggregate all issues from all detectors.

        Args:
            detector_results: Results from all detectors

        Returns:
            List of all issues
        """
        all_issues = []

        for result in detector_results.values():
            if result.success:
                all_issues.extend(result.issues_found)

        # Sort by severity (fatal first, then error, warning, info)
        severity_order = {"fatal": 0, "error": 1, "warning": 2, "info": 3}
        all_issues.sort(
            key=lambda i: (
                severity_order.get(i.severity.value, 4),
                i.detector_name,
                i.issue_id,
            )
        )

        # Apply max issues limit
        max_issues = self.config.max_issues_per_type
        # Group by type and limit each
        from collections import defaultdict
        issues_by_type: dict[str, list] = defaultdict(list)
        for issue in all_issues:
            itype = issue.issue_type.value
            if len(issues_by_type[itype]) < max_issues:
                issues_by_type[itype].append(issue)

        # Flatten
        limited_issues = []
        for issues in issues_by_type.values():
            limited_issues.extend(issues)

        return limited_issues

    def _build_summary(
        self,
        issues: list,
        detector_results: dict[str, DetectorResult]
    ) -> QualitySummary:
        """
        Build quality summary from issues and results.

        Args:
            issues: All issues found
            detector_results: Individual detector results

        Returns:
            Quality summary
        """
        # Count by severity
        info_count = sum(1 for i in issues if i.severity == IssueSeverity.INFO)
        warning_count = sum(1 for i in issues if i.severity == IssueSeverity.WARNING)
        error_count = sum(1 for i in issues if i.severity == IssueSeverity.ERROR)
        fatal_count = sum(1 for i in issues if i.severity == IssueSeverity.FATAL)

        # Count by type
        issues_by_type = {}
        for issue in issues:
            itype = issue.issue_type.value
            issues_by_type[itype] = issues_by_type.get(itype, 0) + 1

        # Get readiness from fluid_domain_gate
        fluid_gate_result = detector_results.get("fluid_domain_gate")
        if fluid_gate_result and fluid_gate_result.success:
            # Check for readiness issue
            readiness = True
            blocking_reasons = []
            for issue in fluid_gate_result.issues_found:
                if issue.issue_type.value == "fluid_domain_not_ready":
                    readiness = False
                    if issue.metrics and "blocking_reasons" in issue.metrics:
                        blocking_reasons = issue.metrics["blocking_reasons"]
                    break
        else:
            readiness = False
            blocking_reasons = ["Fluid domain gate check failed"]

        # Get geometry stats from first detector result
        geometry_stats = None
        for result in detector_results.values():
            if result.metrics and "geometry_stats" in result.metrics:
                geometry_stats = result.metrics["geometry_stats"]
                break

        return QualitySummary(
            total_issues=len(issues),
            info_count=info_count,
            warning_count=warning_count,
            error_count=error_count,
            fatal_count=fatal_count,
            readiness=readiness,
            blocking_reasons=blocking_reasons,
            issues_by_type=issues_by_type,
            geometry_stats=geometry_stats,
        )

    def _make_gate_decision(
        self,
        summary: QualitySummary,
        detector_results: dict[str, DetectorResult]
    ) -> tuple[bool, str]:
        """
        Make the final gate decision.

        Args:
            summary: Quality summary
            detector_results: Individual detector results

        Returns:
            Tuple of (passed, reason)
        """
        # Check for fatal issues
        if self.config.fail_on_fatal and summary.fatal_count > 0:
            return False, f"Found {summary.fatal_count} fatal issue(s)"

        # Check for error issues
        if self.config.fail_on_error and summary.error_count > 0:
            return False, f"Found {summary.error_count} error issue(s)"

        # Check readiness
        if not summary.readiness:
            return False, f"Geometry not ready: {', '.join(summary.blocking_reasons)}"

        # Gate passed
        return True, "Geometry passed all quality checks"

    def _save_report(self, case: Case, report: QualityReport) -> None:
        """
        Save quality report as artifact.

        Args:
            case: Case to associate report with
            report: Quality report to save
        """
        artifacts_dir = self.path_manager.get_cad_dir(case.project_id, case.id)
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        paths = self.get_report_paths(case.project_id, case.id)
        JSONReporter.save(report, paths["quality_report"])
        self._save_json(paths["issues"], [issue.model_dump(mode="json") for issue in report.issues])
        self._save_json(
            paths["topology_refs"],
            self._collect_topology_refs(report),
        )
        self._save_json(
            paths["detector_results"],
            {
                name: result.model_dump(mode="json")
                for name, result in report.detector_results.items()
            },
        )

        # Create artifact record
        artifact = Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.QUALITY_REPORT.value,
            relative_path=f"cad/quality_report.json",
            metadata_json={
                "total_issues": report.summary.total_issues,
                "readiness": report.summary.readiness,
                "gate_passed": report.gate_passed,
                "issue_count": len(report.issues),
                "issues_path": "cad/issues.json",
                "topology_refs_path": "cad/topology_refs.json",
            },
        )
        self.db.add(artifact)

        self.logger.info(f"Saved quality report to {paths['quality_report']}")

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        """Return canonical paths for all quality gate JSON artifacts."""
        cad_dir = get_path_manager().get_cad_dir(project_id, case_id)
        return {
            "quality_report": cad_dir / "quality_report.json",
            "issues": cad_dir / "issues.json",
            "topology_refs": cad_dir / "topology_refs.json",
            "detector_results": cad_dir / "detector_results.json",
        }

    @classmethod
    def load_report(cls, project_id: int, case_id: int) -> QualityReport:
        """Load a saved quality report from disk."""
        report_path = cls.get_report_paths(project_id, case_id)["quality_report"]
        return QualityReport.model_validate_json(report_path.read_text(encoding="utf-8"))

    @classmethod
    def load_issues(cls, project_id: int, case_id: int) -> list[dict[str, Any]]:
        """Load the serialized issues list from disk."""
        issues_path = cls.get_report_paths(project_id, case_id)["issues"]
        if not issues_path.exists():
            report = cls.load_report(project_id, case_id)
            return [issue.model_dump(mode="json") for issue in report.issues]
        return cls._load_json(issues_path)

    @staticmethod
    def _save_json(path: Path, payload: Any) -> None:
        """Save JSON payload using UTF-8 and deterministic indentation."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            JSONReporter.generate_json(payload),
            encoding="utf-8",
        )

    @staticmethod
    def _load_json(path: Path) -> Any:
        """Load JSON payload from disk."""
        import json

        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    @staticmethod
    def _collect_topology_refs(report: QualityReport) -> list[dict[str, Any]]:
        """Extract a flat list of topology references for UI/debug use."""
        refs: list[dict[str, Any]] = []
        for issue in report.issues:
            if issue.topological_ref is not None:
                refs.append(
                    {
                        "issue_id": issue.issue_id,
                        "ref_role": "primary",
                        **issue.topological_ref.model_dump(mode="json"),
                    }
                )
            if issue.multiple_refs:
                for index, ref in enumerate(issue.multiple_refs):
                    refs.append(
                        {
                            "issue_id": issue.issue_id,
                            "ref_role": f"multiple_{index}",
                            **ref.model_dump(mode="json"),
                        }
                    )
            if issue.pair_ref is not None:
                refs.append(
                    {
                        "issue_id": issue.issue_id,
                        "ref_role": "pair_element1",
                        **issue.pair_ref.element1.model_dump(mode="json"),
                    }
                )
                refs.append(
                    {
                        "issue_id": issue.issue_id,
                        "ref_role": "pair_element2",
                        **issue.pair_ref.element2.model_dump(mode="json"),
                    }
                )

    def _update_case_status(
        self,
        case: Case,
        report: QualityReport,
    ) -> None:
        """
        Update case status based on quality check results.

        Args:
            case: Case to update
            report: Quality report results
        """
        state_machine = CaseStateMachine(self.db)

        # Always transition to cad_checked (errors are in the report)
        state_machine.transition(
            case=case,
            new_status=CaseStatus.CAD_CHECKED,
            message=f"CAD quality check complete: {len(report.issues)} issues found",
            metadata={
                "gate_passed": report.gate_passed,
                "readiness": report.summary.readiness,
                "issue_counts": {
                    "total": report.summary.total_issues,
                    "fatal": report.summary.fatal_count,
                    "error": report.summary.error_count,
                    "warning": report.summary.warning_count,
                },
            },
        )
