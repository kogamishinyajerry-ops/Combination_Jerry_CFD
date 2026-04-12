"""Deterministic orchestration-level policy decisions for intervention artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType
from core.domain.models import Artifact
from core.persistence import get_governance
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .schemas import (
    InterventionArtifactBundle,
    InterventionDecisionType,
    InterventionPolicyDecision,
    InterventionStage,
)


class InterventionPolicyService:
    """Classify intervention output into auditable orchestration-level guidance."""

    def __init__(self, *, artifact_store: Optional[ArtifactStore] = None) -> None:
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for policy artifacts."""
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
        intervention_bundle: Optional[InterventionArtifactBundle] = None,
    ) -> InterventionPolicyDecision:
        """Generate, persist, and audit a deterministic intervention policy decision."""

        normalized_stage = self._normalize_stage(stage)
        gov = governance or (get_governance(db, "intervention_policy") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting intervention policy evaluation for case {case_id}",
                metadata={
                    "project_id": project_id,
                    "stage": normalized_stage.value,
                    "case_status": case_status,
                    "bundle_provided": intervention_bundle is not None,
                },
            )

        try:
            decision = self.run(
                case_id=case_id,
                project_id=project_id,
                stage=normalized_stage,
                case_status=case_status,
                intervention_bundle=intervention_bundle,
            )
            decision_path = self.artifact_store.get_intervention_policy_decision_path(case_id)
            decision = decision.model_copy(
                update={
                    "metadata": {
                        **decision.metadata,
                        "artifact_paths": {
                            **decision.metadata.get("artifact_paths", {}),
                            "intervention_policy_decision": str(decision_path),
                        },
                    }
                }
            )
            self.artifact_store.save_intervention_policy_decision(case_id, decision)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    db=db,
                    decision=decision,
                    file_path=decision_path,
                )

            if gov is not None:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Intervention policy evaluation completed for case {case_id}",
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                        "decision_type": decision.decision_type.value,
                        "requires_human_review": decision.requires_human_review,
                        "artifact_path": str(decision_path),
                    },
                )

            return decision
        except Exception as exc:
            if db is not None:
                db.rollback()
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Intervention policy evaluation failed: {exc}",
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
        intervention_bundle: Optional[InterventionArtifactBundle] = None,
    ) -> InterventionPolicyDecision:
        """Generate a deterministic policy decision without executing any recovery action."""

        normalized_stage = self._normalize_stage(stage)
        bundle = intervention_bundle or self._load_bundle(case_id)
        source_artifacts = bundle.brief.metadata.get("artifact_paths", {})
        allowed_actions = self._extract_approved_actions(bundle)
        escalation_required = bundle.escalation_report.escalation_required
        blocking_failures = bundle.failure_attribution.blocking_failures

        if escalation_required and normalized_stage in {
            InterventionStage.NUMERICS_VALIDATION,
            InterventionStage.PHYSICS_VALIDATION,
        }:
            decision_type = InterventionDecisionType.ESCALATE
            rationale = (
                f"{normalized_stage.value} produced a review-state outcome with "
                f"{blocking_failures} blocking failures; escalate to human review with the attached evidence."
            )
        elif escalation_required or allowed_actions:
            decision_type = InterventionDecisionType.OPERATOR_GUIDANCE
            rationale = (
                f"{normalized_stage.value} intervention output should be surfaced as operator guidance. "
                f"Advisory recovery actions are provided for manual review only."
            )
        else:
            decision_type = InterventionDecisionType.MONITOR_ONLY
            rationale = (
                f"{normalized_stage.value} intervention output is advisory-only and should be monitored without escalation."
            )

        return InterventionPolicyDecision(
            case_id=case_id,
            project_id=project_id,
            stage=normalized_stage,
            case_status=case_status,
            source_intervention_artifacts={
                "intervention_brief": source_artifacts.get("intervention_brief"),
                "failure_attribution_report": source_artifacts.get("failure_attribution_report"),
                "recovery_recommendation": source_artifacts.get("recovery_recommendation"),
                "escalation_report": source_artifacts.get("escalation_report"),
            },
            decision_type=decision_type,
            rationale=rationale,
            requires_human_review=(
                bundle.recovery_recommendation.requires_human_review
                or bundle.escalation_report.escalation_required
            ),
            approved_recovery_actions=allowed_actions,
            metadata={
                "blocking_failures": blocking_failures,
                "warnings_count": bundle.failure_attribution.warnings_count,
                "escalation_required": escalation_required,
                "policy_boundary": "advisory_only",
            },
        )

    def _load_bundle(self, case_id: int) -> InterventionArtifactBundle:
        """Load the canonical intervention bundle from the artifact store."""

        from .schemas import (
            EscalationReport,
            FailureAttributionReport,
            InterventionBrief,
            RecoveryRecommendation,
        )

        brief = self.artifact_store.load_intervention_brief(case_id, InterventionBrief)
        attribution = self.artifact_store.load_failure_attribution_report(case_id, FailureAttributionReport)
        recommendation = self.artifact_store.load_recovery_recommendation(case_id, RecoveryRecommendation)
        escalation = self.artifact_store.load_escalation_report(case_id, EscalationReport)
        if brief is None or attribution is None or recommendation is None or escalation is None:
            raise FileNotFoundError(
                f"Canonical intervention artifacts are incomplete for case {case_id}; cannot evaluate policy."
            )
        return InterventionArtifactBundle(
            brief=brief,
            failure_attribution=attribution,
            recovery_recommendation=recommendation,
            escalation_report=escalation,
        )

    @staticmethod
    def _extract_approved_actions(bundle: InterventionArtifactBundle) -> list[str]:
        actions: list[str] = []
        for recommendation in bundle.recovery_recommendation.recommended_actions:
            for action in recommendation.allowed_operator_actions:
                if action not in actions:
                    actions.append(action)
        return actions

    @staticmethod
    def _normalize_stage(stage: Union[str, InterventionStage]) -> InterventionStage:
        if isinstance(stage, InterventionStage):
            return stage
        try:
            return InterventionStage(str(stage))
        except ValueError:
            return InterventionStage.UNKNOWN

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        db: Session,
        decision: InterventionPolicyDecision,
        file_path: Path,
    ) -> None:
        relative_path = f"case_{case_id}/intervention/intervention_policy_decision.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.INTERVENTION_POLICY_DECISION.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.INTERVENTION_POLICY_DECISION.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = {
            "decision_type": decision.decision_type.value,
            "requires_human_review": decision.requires_human_review,
            "approved_recovery_actions": decision.approved_recovery_actions,
            **decision.metadata,
        }
        artifact.size_bytes = file_path.stat().st_size if file_path.exists() else None
        db.add(artifact)
        db.commit()
