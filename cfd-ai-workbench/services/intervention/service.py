"""Service-owned skeleton for the advisory intervention layer."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus
from core.domain.models import Artifact, Case
from core.persistence import get_governance
from core.storage.artifact_store import ArtifactStore, get_artifact_store
from services.mesh_validation.schemas import MeshValidationReport
from services.numerics_validation.schemas import NumericsValidationReport
from services.objective_validation.schemas import ObjectiveValidationReport
from services.physics_validation.schemas import PhysicsValidationReport
from services.preflight.schemas import PreflightReport

from .adapters.base import BaseInterventionAdapter
from .adapters.stub import StubInterventionAdapter
from .schemas import (
    EscalationReport,
    FailureAttributionReport,
    InterventionArtifactBundle,
    InterventionContext,
    InterventionRequest,
    InterventionStage,
    RecoveryRecommendation,
)

logger = logging.getLogger(__name__)


class InterventionService:
    """Generate advisory intervention artifacts from existing QA reports."""

    def __init__(
        self,
        *,
        adapter: Optional[BaseInterventionAdapter] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.adapter = adapter or StubInterventionAdapter()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for intervention artifacts."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        project_id: int,
        stage: Union[str, InterventionStage],
        case_status: str,
        db: Optional[Session] = None,
        governance: Any | None = None,
        report_paths: Optional[Dict[str, Union[str, Path]]] = None,
        trigger_reason: Optional[str] = None,
    ) -> InterventionArtifactBundle:
        """Run intervention analysis with canonical persistence and governance."""

        normalized_stage = self._normalize_stage(stage)
        gov = governance or (get_governance(db, "intervention") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting intervention analysis for case {case_id}",
                metadata={
                    "project_id": project_id,
                    "stage": normalized_stage.value,
                    "case_status": case_status,
                    "report_paths_provided": bool(report_paths),
                    "adapter": self.adapter.adapter_name,
                },
            )

        try:
            bundle = self.run(
                case_id=case_id,
                project_id=project_id,
                stage=normalized_stage,
                case_status=case_status,
                report_paths=report_paths,
                trigger_reason=trigger_reason,
            )
            bundle, artifact_paths = self._persist_bundle(case_id=case_id, bundle=bundle)

            if db is not None:
                self._upsert_artifact_records(
                    case_id=case_id,
                    db=db,
                    bundle=bundle,
                    artifact_paths=artifact_paths,
                )

            if gov is not None:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Intervention analysis completed for case {case_id}",
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                        "adapter": self.adapter.adapter_name,
                        "generated_artifacts": {
                            name: str(path) for name, path in artifact_paths.items()
                        },
                        "escalation_required": bundle.escalation_report.escalation_required,
                    },
                )

            return bundle
        except Exception as exc:
            if db is not None:
                db.rollback()
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Intervention analysis failed: {exc}",
                    error=exc,
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                    },
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        project_id: int,
        stage: Union[str, InterventionStage],
        case_status: str,
        report_paths: Optional[Dict[str, Union[str, Path]]] = None,
        trigger_reason: Optional[str] = None,
    ) -> InterventionArtifactBundle:
        """Generate deterministic advisory artifacts without performing any runtime mutation."""

        normalized_stage = self._normalize_stage(stage)
        request = InterventionRequest(
            case_id=case_id,
            project_id=project_id,
            stage=normalized_stage,
            case_status=case_status,
            trigger_reason=trigger_reason,
            report_paths={
                key: str(path) if path is not None else None
                for key, path in (report_paths or {}).items()
            },
            metadata={"adapter": self.adapter.adapter_name},
        )
        context = self._load_context(case_id=case_id, report_paths=report_paths)
        return self.adapter.build_artifacts(request=request, context=context)

    def trigger_for_qa_outcome(
        self,
        *,
        case_id: int,
        stage: Union[str, InterventionStage],
        qa_report: Any,
        db: Optional[Session] = None,
        governance: Any | None = None,
        project_id: Optional[int] = None,
        case_status: Optional[str] = None,
        report_paths: Optional[Dict[str, Union[str, Path]]] = None,
        trigger_reason: Optional[str] = None,
    ) -> Optional[InterventionArtifactBundle]:
        """Run intervention only when a QA outcome actually leaves the case in needs_review."""

        if qa_report is None or getattr(qa_report, "can_proceed", True):
            return None

        normalized_stage = self._normalize_stage(stage)
        resolved_project_id, resolved_case_status = self._resolve_case_details(
            case_id=case_id,
            db=db,
            project_id=project_id,
            case_status=case_status,
        )
        if resolved_case_status != CaseStatus.NEEDS_REVIEW.value:
            return None
        if resolved_project_id is None:
            logger.warning(
                "Skipping intervention trigger for case %s at stage %s because project_id could not be resolved.",
                case_id,
                normalized_stage.value,
            )
            return None

        merged_report_paths = self._merge_report_paths(
            case_id=case_id,
            stage=normalized_stage,
            qa_report=qa_report,
            explicit_report_paths=report_paths,
        )
        return self.run_governed(
            case_id=case_id,
            project_id=resolved_project_id,
            stage=normalized_stage,
            case_status=resolved_case_status,
            db=db,
            governance=governance,
            report_paths=merged_report_paths,
            trigger_reason=trigger_reason
            or f"{normalized_stage.value} reported can_proceed=false and the case entered needs_review.",
        )

    def _load_context(
        self,
        *,
        case_id: int,
        report_paths: Optional[Dict[str, Union[str, Path]]] = None,
    ) -> InterventionContext:
        report_paths = report_paths or {}
        resolved_paths = {
            "preflight_report": Path(report_paths["preflight_report"]).resolve()
            if report_paths.get("preflight_report")
            else self.artifact_store.get_preflight_report_path(case_id),
            "mesh_validation_report": Path(report_paths["mesh_validation_report"]).resolve()
            if report_paths.get("mesh_validation_report")
            else self.artifact_store.get_mesh_validation_report_path(case_id),
            "numerics_validation_report": Path(report_paths["numerics_validation_report"]).resolve()
            if report_paths.get("numerics_validation_report")
            else self.artifact_store.get_numerics_validation_report_path(case_id),
            "physics_validation_report": Path(report_paths["physics_validation_report"]).resolve()
            if report_paths.get("physics_validation_report")
            else self.artifact_store.get_physics_validation_report_path(case_id),
            "objective_validation_report": Path(report_paths["objective_validation_report"]).resolve()
            if report_paths.get("objective_validation_report")
            else self.artifact_store.get_objective_validation_report_path(case_id),
        }
        loaders = {
            "preflight_report": PreflightReport,
            "mesh_validation_report": MeshValidationReport,
            "numerics_validation_report": NumericsValidationReport,
            "physics_validation_report": PhysicsValidationReport,
            "objective_validation_report": ObjectiveValidationReport,
        }

        loaded_reports: Dict[str, Optional[dict[str, Any]]] = {}
        available_reports: list[str] = []
        consumed_artifacts: dict[str, Optional[str]] = {}
        for key, model_class in loaders.items():
            path = resolved_paths[key]
            consumed_artifacts[key] = str(path)
            if not path.exists():
                loaded_reports[key] = None
                continue
            loaded = model_class.model_validate_json(path.read_text(encoding="utf-8"))
            loaded_reports[key] = loaded.model_dump(mode="json")
            available_reports.append(key)

        return InterventionContext(
            consumed_artifacts=consumed_artifacts,
            available_reports=available_reports,
            preflight_report=loaded_reports["preflight_report"],
            mesh_validation_report=loaded_reports["mesh_validation_report"],
            numerics_validation_report=loaded_reports["numerics_validation_report"],
            physics_validation_report=loaded_reports["physics_validation_report"],
            objective_validation_report=loaded_reports["objective_validation_report"],
            metadata={"case_id": case_id},
        )

    def _persist_bundle(
        self,
        *,
        case_id: int,
        bundle: InterventionArtifactBundle,
    ) -> tuple[InterventionArtifactBundle, Dict[str, Path]]:
        artifact_paths = {
            "intervention_brief": self.artifact_store.get_intervention_brief_path(case_id),
            "failure_attribution_report": self.artifact_store.get_failure_attribution_report_path(case_id),
            "recovery_recommendation": self.artifact_store.get_recovery_recommendation_path(case_id),
            "escalation_report": self.artifact_store.get_escalation_report_path(case_id),
        }
        metadata_update = {"artifact_paths": {name: str(path) for name, path in artifact_paths.items()}}
        bundle = InterventionArtifactBundle(
            brief=bundle.brief.model_copy(update={"metadata": {**bundle.brief.metadata, **metadata_update}}),
            failure_attribution=bundle.failure_attribution.model_copy(
                update={"metadata": {**bundle.failure_attribution.metadata, **metadata_update}}
            ),
            recovery_recommendation=bundle.recovery_recommendation.model_copy(
                update={"metadata": {**bundle.recovery_recommendation.metadata, **metadata_update}}
            ),
            escalation_report=bundle.escalation_report.model_copy(
                update={"metadata": {**bundle.escalation_report.metadata, **metadata_update}}
            ),
        )

        self.artifact_store.save_intervention_brief(case_id, bundle.brief)
        self.artifact_store.save_failure_attribution_report(case_id, bundle.failure_attribution)
        self.artifact_store.save_recovery_recommendation(case_id, bundle.recovery_recommendation)
        self.artifact_store.save_escalation_report(case_id, bundle.escalation_report)
        return bundle, artifact_paths

    def _upsert_artifact_records(
        self,
        *,
        case_id: int,
        db: Session,
        bundle: InterventionArtifactBundle,
        artifact_paths: Dict[str, Path],
    ) -> None:
        artifact_specs = [
            (
                ArtifactType.INTERVENTION_BRIEF,
                "case_{case_id}/intervention/intervention_brief.json",
                artifact_paths["intervention_brief"],
                bundle.brief.summary,
                bundle.brief.metadata,
            ),
            (
                ArtifactType.FAILURE_ATTRIBUTION_REPORT,
                "case_{case_id}/intervention/failure_attribution_report.json",
                artifact_paths["failure_attribution_report"],
                bundle.failure_attribution.primary_failure_mode,
                bundle.failure_attribution.metadata,
            ),
            (
                ArtifactType.RECOVERY_RECOMMENDATION,
                "case_{case_id}/intervention/recovery_recommendation.json",
                artifact_paths["recovery_recommendation"],
                bundle.recovery_recommendation.recommendation_summary,
                bundle.recovery_recommendation.metadata,
            ),
            (
                ArtifactType.ESCALATION_REPORT,
                "case_{case_id}/intervention/escalation_report.json",
                artifact_paths["escalation_report"],
                bundle.escalation_report.escalation_summary,
                bundle.escalation_report.metadata,
            ),
        ]
        for artifact_type, relative_template, path, summary, metadata in artifact_specs:
            relative_path = relative_template.format(case_id=case_id)
            artifact = (
                db.query(Artifact)
                .filter(
                    Artifact.case_id == case_id,
                    Artifact.artifact_type == artifact_type.value,
                    Artifact.relative_path == relative_path,
                )
                .first()
            )
            if artifact is None:
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type=artifact_type.value,
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=relative_path,
                )

            artifact.status = ArtifactStatus.COMPLETED.value
            artifact.file_path = str(path)
            artifact.metadata_path = str(path)
            artifact.metadata_json = {
                "summary": summary,
                **metadata,
            }
            artifact.size_bytes = path.stat().st_size if path.exists() else None
            db.add(artifact)
        db.commit()

    @staticmethod
    def _normalize_stage(stage: Union[str, InterventionStage]) -> InterventionStage:
        if isinstance(stage, InterventionStage):
            return stage
        try:
            return InterventionStage(str(stage))
        except ValueError:
            return InterventionStage.UNKNOWN

    @staticmethod
    def _resolve_case_details(
        *,
        case_id: int,
        db: Optional[Session],
        project_id: Optional[int],
        case_status: Optional[str],
    ) -> tuple[Optional[int], Optional[str]]:
        resolved_project_id = project_id
        resolved_case_status = case_status
        if db is None:
            return resolved_project_id, resolved_case_status

        case = db.query(Case).filter(Case.id == case_id).first()
        if case is None:
            return resolved_project_id, resolved_case_status
        if resolved_project_id is None:
            resolved_project_id = case.project_id
        if resolved_case_status is None:
            resolved_case_status = case.status
        return resolved_project_id, resolved_case_status

    def _merge_report_paths(
        self,
        *,
        case_id: int,
        stage: InterventionStage,
        qa_report: Any,
        explicit_report_paths: Optional[Dict[str, Union[str, Path]]],
    ) -> Dict[str, str]:
        merged: Dict[str, str] = {
            key: str(value)
            for key, value in (explicit_report_paths or {}).items()
            if value is not None
        }
        metadata = getattr(qa_report, "metadata", {}) or {}
        artifact_paths = metadata.get("artifact_paths", {}) or {}
        for key, value in artifact_paths.items():
            if value is not None:
                merged[key] = str(value)

        canonical_stage_paths = {
            InterventionStage.PREFLIGHT: {
                "preflight_report": self.artifact_store.get_preflight_report_path(case_id)
            },
            InterventionStage.MESH_VALIDATION: {
                "mesh_validation_report": self.artifact_store.get_mesh_validation_report_path(case_id)
            },
            InterventionStage.NUMERICS_VALIDATION: {
                "numerics_validation_report": self.artifact_store.get_numerics_validation_report_path(case_id)
            },
            InterventionStage.PHYSICS_VALIDATION: {
                "physics_validation_report": self.artifact_store.get_physics_validation_report_path(case_id)
            },
            InterventionStage.OBJECTIVE_VALIDATION: {
                "objective_validation_report": self.artifact_store.get_objective_validation_report_path(case_id)
            },
        }
        for key, value in canonical_stage_paths.get(stage, {}).items():
            merged.setdefault(key, str(value))
        return merged
