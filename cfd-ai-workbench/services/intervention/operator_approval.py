"""Governed operator-facing acknowledgement layer for advisory recovery playbooks."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType
from core.domain.models import Artifact
from core.persistence import get_governance
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .schemas import (
    InterventionStage,
    OperatorApprovalDecision,
    OperatorIdentityProvenance,
    OperatorDecisionType,
    RecoveryPlaybookSelection,
)


class OperatorApprovalService:
    """Persist explicit operator decisions without executing any recovery action."""

    def __init__(self, *, artifact_store: Optional[ArtifactStore] = None) -> None:
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for operator-approval artifacts."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        project_id: int,
        stage: InterventionStage | str,
        case_status: str,
        operator_decision: OperatorDecisionType | str,
        notes: Optional[str] = None,
        acknowledged_by: Optional[str] = None,
        operator_identity: Optional[OperatorIdentityProvenance | dict[str, Any]] = None,
        acknowledged_at: Optional[datetime] = None,
        db: Optional[Session] = None,
        governance: Any | None = None,
        recovery_playbook_selection: Optional[RecoveryPlaybookSelection] = None,
    ) -> OperatorApprovalDecision:
        """Record, persist, and audit an explicit operator acknowledgement decision."""

        normalized_stage = self._normalize_stage(stage)
        normalized_decision = self._normalize_decision(operator_decision)
        normalized_identity = self._normalize_operator_identity(
            operator_identity=operator_identity,
            acknowledged_by=acknowledged_by,
        )
        acknowledged_by_summary = self._resolve_acknowledged_by_summary(
            acknowledged_by=acknowledged_by,
            operator_identity=normalized_identity,
        )
        gov = governance or (get_governance(db, "operator_approval") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting operator approval recording for case {case_id}",
                metadata={
                    "project_id": project_id,
                    "stage": normalized_stage.value,
                    "case_status": case_status,
                    "operator_decision": normalized_decision.value,
                    "selection_provided": recovery_playbook_selection is not None,
                    "acknowledged_by": acknowledged_by_summary,
                    "operator_identity": (
                        normalized_identity.model_dump(mode="json") if normalized_identity is not None else None
                    ),
                },
            )

        try:
            decision = self.run(
                case_id=case_id,
                project_id=project_id,
                stage=normalized_stage,
                case_status=case_status,
                operator_decision=normalized_decision,
                notes=notes,
                acknowledged_by=acknowledged_by_summary,
                operator_identity=normalized_identity,
                acknowledged_at=acknowledged_at,
                recovery_playbook_selection=recovery_playbook_selection,
            )
            decision_path = self.artifact_store.get_operator_approval_decision_path(case_id)
            decision = decision.model_copy(
                update={
                    "metadata": {
                        **decision.metadata,
                        "artifact_paths": {
                            **decision.metadata.get("artifact_paths", {}),
                            "operator_approval_decision": str(decision_path),
                        },
                    }
                }
            )
            self.artifact_store.save_operator_approval_decision(case_id, decision)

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
                    message=f"Operator approval recorded for case {case_id}",
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                        "operator_decision": normalized_decision.value,
                        "requires_human_review": decision.requires_human_review,
                        "artifact_path": str(decision_path),
                        "state_transition_applied": False,
                    },
                )

            return decision
        except Exception as exc:
            if db is not None:
                db.rollback()
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Operator approval recording failed: {exc}",
                    error=exc,
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                        "operator_decision": normalized_decision.value,
                    },
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        project_id: int,
        stage: InterventionStage | str,
        case_status: str,
        operator_decision: OperatorDecisionType | str,
        notes: Optional[str] = None,
        acknowledged_by: Optional[str] = None,
        operator_identity: Optional[OperatorIdentityProvenance | dict[str, Any]] = None,
        acknowledged_at: Optional[datetime] = None,
        recovery_playbook_selection: Optional[RecoveryPlaybookSelection] = None,
    ) -> OperatorApprovalDecision:
        """Create a non-executing operator acknowledgement from a playbook selection."""

        normalized_stage = self._normalize_stage(stage)
        normalized_decision = self._normalize_decision(operator_decision)
        normalized_identity = self._normalize_operator_identity(
            operator_identity=operator_identity,
            acknowledged_by=acknowledged_by,
        )
        acknowledged_by_summary = self._resolve_acknowledged_by_summary(
            acknowledged_by=acknowledged_by,
            operator_identity=normalized_identity,
        )
        selection = recovery_playbook_selection or self._load_recovery_playbook_selection(case_id)

        return OperatorApprovalDecision(
            case_id=case_id,
            project_id=project_id,
            stage=normalized_stage,
            case_status=case_status,
            source_recovery_playbook_selection={
                "recovery_playbook_selection": selection.metadata.get("artifact_paths", {}).get(
                    "recovery_playbook_selection"
                ),
                "decision_type": selection.source_policy_decision.get("decision_type"),
            },
            operator_decision=normalized_decision,
            notes=notes,
            requires_human_review=True,
            acknowledged_at=acknowledged_at or datetime.utcnow(),
            acknowledged_by=acknowledged_by_summary,
            operator_identity=normalized_identity,
            metadata={
                "selected_playbooks": [playbook.playbook_id for playbook in selection.selected_playbooks],
                "manual_next_steps": list(selection.manual_next_steps),
                "disallowed_actions": list(selection.disallowed_actions),
                "approval_boundary": "non_executing",
                "state_transition_applied": False,
            },
        )

    def _load_recovery_playbook_selection(self, case_id: int) -> RecoveryPlaybookSelection:
        selection = self.artifact_store.load_recovery_playbook_selection(
            case_id,
            RecoveryPlaybookSelection,
        )
        if selection is None:
            raise FileNotFoundError(
                f"Canonical recovery playbook selection is missing for case {case_id}; cannot record operator approval."
            )
        return selection

    @staticmethod
    def _normalize_stage(stage: InterventionStage | str) -> InterventionStage:
        if isinstance(stage, InterventionStage):
            return stage
        try:
            return InterventionStage(str(stage))
        except ValueError:
            return InterventionStage.UNKNOWN

    @staticmethod
    def _normalize_decision(operator_decision: OperatorDecisionType | str) -> OperatorDecisionType:
        if isinstance(operator_decision, OperatorDecisionType):
            return operator_decision
        return OperatorDecisionType(str(operator_decision))

    @staticmethod
    def _normalize_operator_identity(
        *,
        operator_identity: Optional[OperatorIdentityProvenance | dict[str, Any]],
        acknowledged_by: Optional[str],
    ) -> Optional[OperatorIdentityProvenance]:
        if isinstance(operator_identity, OperatorIdentityProvenance):
            return operator_identity
        if isinstance(operator_identity, dict):
            return OperatorIdentityProvenance(**operator_identity)
        if acknowledged_by:
            return OperatorIdentityProvenance(
                display_name=acknowledged_by,
                identifier=acknowledged_by,
                source="legacy_acknowledgement",
                method="legacy_string_input",
            )
        return None

    @staticmethod
    def _resolve_acknowledged_by_summary(
        *,
        acknowledged_by: Optional[str],
        operator_identity: Optional[OperatorIdentityProvenance],
    ) -> Optional[str]:
        if acknowledged_by:
            return acknowledged_by
        if operator_identity is None:
            return None
        return (
            operator_identity.display_name
            or operator_identity.user_id
            or operator_identity.identifier
        )

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        db: Session,
        decision: OperatorApprovalDecision,
        file_path: Path,
    ) -> None:
        relative_path = f"case_{case_id}/intervention/operator_approval_decision.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.OPERATOR_APPROVAL_DECISION.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.OPERATOR_APPROVAL_DECISION.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = {
            "operator_decision": decision.operator_decision.value,
            "requires_human_review": decision.requires_human_review,
            "acknowledged_by": decision.acknowledged_by,
            "operator_identity": (
                decision.operator_identity.model_dump(mode="json")
                if decision.operator_identity is not None
                else None
            ),
            **decision.metadata,
        }
        artifact.size_bytes = file_path.stat().st_size if file_path.exists() else None
        db.add(artifact)
        db.commit()
