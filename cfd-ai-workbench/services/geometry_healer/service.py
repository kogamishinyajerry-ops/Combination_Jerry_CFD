"""Geometry Healer Service - Step 3 orchestration with governance."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, CaseStatus, EventType
from core.domain.models import Case
from core.persistence import get_governance
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger
from services.cad_quality_gate.schemas import QualityReport

from .actions.registry import HealingActionRegistry
from .config import GeometryHealerConfig
from .schemas import (
    GeometryStability,
    HealingActionRecord,
    HealingActionType,
    HealingReport,
    HealingSummary,
)

logger = get_logger(__name__)


class GeometryHealerService:
    """Coordinate Step 3 geometry healing actions with full governance."""

    def __init__(
        self,
        db: Optional[Session] = None,
        config: Optional[GeometryHealerConfig] = None,
        registry: Optional[HealingActionRegistry] = None,
    ) -> None:
        self.db = db
        self.config = config or GeometryHealerConfig()
        self.registry = registry or HealingActionRegistry()

    def heal_geometry(
        self,
        case_id: int,
        cad_geometry_path: str,
        db: Session,
        quality_report: Optional[QualityReport] = None,
        output_dir: Optional[str] = None,
        action_plan: Optional[list[HealingActionType]] = None,
    ) -> HealingReport:
        """
        Run healing workflow with full event emission and artifact registration.

        Args:
            case_id: Case ID
            cad_geometry_path: Path to CAD geometry file
            db: Database session
            quality_report: Optional quality report from Step 2
            output_dir: Optional output directory
            action_plan: Optional list of healing actions to run

        Returns:
            HealingReport with results
        """
        # Initialize governance
        gov = get_governance(db, "geometry_healer")

        # Get case
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting geometry healing for {cad_geometry_path}",
            metadata={"input_path": cad_geometry_path},
        )

        try:
            started_at = datetime.now()
            geometry_path = Path(cad_geometry_path)
            if not geometry_path.exists():
                raise ValueError(f"CAD geometry not found: {cad_geometry_path}")

            if action_plan is None:
                action_plan = self._create_action_plan(quality_report)

            if output_dir is None:
                output_dir = str(geometry_path.parent / "healed")
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            action_records: list[HealingActionRecord] = []
            current_shape: Any = None

            for action_type in action_plan:
                action = self.registry.get_action(action_type)
                if action is None:
                    logger.warning(f"Healing action not registered: {action_type.value}")
                    continue

                result = action.execute(
                    self.registry.create_context(
                        shape=current_shape,
                        case_id=case_id,
                        config=self.config,
                        quality_report=quality_report,
                        input_file_path=str(geometry_path),
                    )
                )
                action_records.append(
                    HealingActionRecord(
                        action_type=action_type,
                        success=result.success,
                        message=result.message,
                        parameters=getattr(result, "parameters", {}) or {},
                        affected_entities_count=result.affected_count or 0,
                        before_metrics=result.before_metrics,
                        after_metrics=result.after_metrics,
                        error_details=result.error_details,
                        duration_ms=result.duration_ms,
                    )
                )
                if result.output_shape is not None:
                    current_shape = result.output_shape

            readiness, blocking_failures = self._assess_readiness(current_shape, action_records)
            summary = self._create_summary(action_records, readiness, blocking_failures)

            # Determine output path
            path_manager = get_path_manager()
            artifacts_dir = path_manager.get_case_dir(case.project_id, case_id) / "artifacts" / "healing"
            artifacts_dir.mkdir(parents=True, exist_ok=True)
            output_geometry_path = artifacts_dir / f"healed_{case_id}.step"

            self._save_output_geometry(geometry_path, output_geometry_path)

            # Create report
            report = HealingReport(
                case_id=case_id,
                source_geometry=str(geometry_path),
                started_at=started_at,
                finished_at=datetime.now(),
                actions=action_records,
                summary=summary,
                output_geometry_path=str(output_geometry_path),
                output_geometry_format="STEP",
            )

            # Determine status and emit appropriate event
            if summary.blocking_failures:
                # Partial success - some issues remain
                new_status = CaseStatus.HEALED_WITH_ISSUES
                gov.emit_partial(
                    case_id=case_id,
                    message=f"Healing completed with {len(blocking_failures)} remaining issues",
                    artifacts=[
                        {
                            "artifact_type": ArtifactType.HEALING_REPORT,
                            "content": report,
                            "relative_path": f"artifacts/healing/healing_report.json",
                            "metadata": {"readiness": readiness},
                        },
                        {
                            "artifact_type": ArtifactType.GEOMETRY_HEALED,
                            "content": {"path": str(output_geometry_path)},
                            "relative_path": f"artifacts/healing/healed_{case_id}.json",
                        },
                    ],
                    metadata={
                        "blocking_failures": blocking_failures,
                        "actions_successful": summary.success_count,
                        "actions_failed": summary.failed_count,
                    },
                )
            else:
                # Full success
                new_status = CaseStatus.HEALED
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Healing completed successfully: {summary.issues_resolved} issues resolved",
                    artifacts=[
                        {
                            "artifact_type": ArtifactType.HEALING_REPORT,
                            "content": report,
                            "relative_path": f"artifacts/healing/healing_report.json",
                            "metadata": {"readiness": True},
                        },
                        {
                            "artifact_type": ArtifactType.GEOMETRY_HEALED,
                            "content": {"path": str(output_geometry_path)},
                            "relative_path": f"artifacts/healing/healed_{case_id}.json",
                        },
                    ],
                    metadata={
                        "issues_resolved": summary.issues_resolved,
                        "geometry_stability": summary.geometry_stability.value,
                    },
                )

            # Update case status
            case.set_status(new_status)
            db.add(case)
            db.commit()

            return report

        except Exception as e:
            logger.error(f"Healing failed for case {case_id}: {e}")
            gov.emit_failed(
                case_id=case_id,
                message=f"Healing failed: {str(e)}",
                error=e,
                metadata={"input_path": cad_geometry_path},
            )
            raise

    @staticmethod
    def get_report_paths(project_id: int, case_id: int) -> dict[str, Path]:
        """Return canonical paths for Step 3 healing artifacts."""
        case_dir = get_path_manager().get_case_dir(project_id, case_id)
        healing_dir = case_dir / "artifacts" / "healing"
        healing_dir.mkdir(parents=True, exist_ok=True)
        return {
            "healing_report": healing_dir / "healing_report.json",
            "residual_report": healing_dir / "residual_issue_report.json",
            "healed_geometry": healing_dir / f"healed_{case_id}.step",
        }

    @classmethod
    def load_report(cls, project_id: int, case_id: int) -> HealingReport:
        """Load a persisted healing report."""
        path = cls.get_report_paths(project_id, case_id)["healing_report"]
        return HealingReport.model_validate_json(path.read_text(encoding="utf-8"))

    def _create_action_plan(
        self, quality_report: Optional[QualityReport]
    ) -> list[HealingActionType]:
        """Create a conservative action plan from quality issues."""
        if quality_report is None:
            return [
                HealingActionType.HEAL_SHAPES,
                HealingActionType.SEW_FACES,
                HealingActionType.TOLERANCE_REPAIR,
                HealingActionType.RESIDUAL_RECHECK,
            ]

        issue_to_action = {
            "duplicate_shape": HealingActionType.REMOVE_DUPLICATES,
            "overlapping_solid": HealingActionType.REMOVE_DUPLICATES,
            "loose_faces": HealingActionType.SEW_FACES,
            "open_edge": HealingActionType.SEW_FACES,
            "non_manifold_topology": HealingActionType.HEAL_SHAPES,
            "small_face": HealingActionType.SMALL_FEATURE_CLEANUP,
            "tiny_face": HealingActionType.SMALL_FEATURE_CLEANUP,
        }

        ordered: list[HealingActionType] = []
        seen: set[HealingActionType] = set()
        for issue in quality_report.issues:
            action = issue_to_action.get(getattr(issue.issue_type, "value", issue.issue_type))
            if action and action not in seen:
                ordered.append(action)
                seen.add(action)

        if HealingActionType.HEAL_SHAPES not in seen:
            ordered.insert(0, HealingActionType.HEAL_SHAPES)
        if HealingActionType.RESIDUAL_RECHECK not in seen:
            ordered.append(HealingActionType.RESIDUAL_RECHECK)
        return ordered

    def _assess_readiness(
        self, shape: Any, action_records: list[HealingActionRecord]
    ) -> tuple[bool, list[str]]:
        """Assess readiness for domain building from action outputs."""
        blocking_failures: list[str] = []
        for record in reversed(action_records):
            if record.action_type == HealingActionType.RESIDUAL_RECHECK and record.after_metrics:
                is_ready = record.after_metrics.get("is_ready", True)
                failures = record.after_metrics.get("blocking_failures", [])
                if not is_ready:
                    blocking_failures.extend(failures)
                return is_ready, blocking_failures

        critical_failures = [record.error_details for record in action_records if not record.success and record.error_details]
        if critical_failures:
            return False, critical_failures
        return True, []

    def _create_summary(
        self,
        action_records: list[HealingActionRecord],
        readiness: bool,
        blocking_failures: list[str],
    ) -> HealingSummary:
        success_count = sum(1 for record in action_records if record.success)
        failed_count = len(action_records) - success_count
        if failed_count > 0:
            stability = GeometryStability.DEGRADED
        elif success_count == 0:
            stability = GeometryStability.UNCHANGED
        elif any(record.affected_entities_count > 0 for record in action_records if record.success):
            stability = GeometryStability.IMPROVED
        else:
            stability = GeometryStability.STABLE

        issues_resolved = sum(
            record.affected_entities_count for record in action_records if record.success
        )
        return HealingSummary(
            actions_run=len(action_records),
            success_count=success_count,
            failed_count=failed_count,
            geometry_stability=stability,
            residual_readiness=readiness,
            blocking_failures=blocking_failures,
            issues_resolved=issues_resolved,
            issues_remaining=len(blocking_failures),
        )

    @staticmethod
    def _save_output_geometry(source_geometry_path: Path, output_geometry_path: Path) -> None:
        """Persist healed geometry as a simple copied STEP placeholder."""
        output_geometry_path.parent.mkdir(parents=True, exist_ok=True)
        output_geometry_path.write_bytes(source_geometry_path.read_bytes())
