"""Deterministic selector for advisory recovery playbooks."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType
from core.domain.models import Artifact
from core.persistence import get_governance
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .playbooks import DEFAULT_DISALLOWED_ACTIONS, PLAYBOOK_LIBRARY
from .schemas import (
    InterventionDecisionType,
    InterventionPolicyDecision,
    InterventionStage,
    RecoveryPlaybookRef,
    RecoveryPlaybookSelection,
)


class RecoveryPlaybookSelector:
    """Select approved manual next steps from a policy decision without executing anything."""

    def __init__(self, *, artifact_store: Optional[ArtifactStore] = None) -> None:
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for recovery-selector artifacts."""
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
        db: Optional[Session] = None,
        governance: Any | None = None,
        policy_decision: Optional[InterventionPolicyDecision] = None,
    ) -> RecoveryPlaybookSelection:
        """Generate, persist, and audit a deterministic playbook selection."""

        normalized_stage = self._normalize_stage(stage)
        gov = governance or (get_governance(db, "recovery_playbook_selector") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting recovery playbook selection for case {case_id}",
                metadata={
                    "project_id": project_id,
                    "stage": normalized_stage.value,
                    "case_status": case_status,
                    "policy_provided": policy_decision is not None,
                },
            )

        try:
            selection = self.run(
                case_id=case_id,
                project_id=project_id,
                stage=normalized_stage,
                case_status=case_status,
                policy_decision=policy_decision,
            )
            selection_path = self.artifact_store.get_recovery_playbook_selection_path(case_id)
            selection = selection.model_copy(
                update={
                    "metadata": {
                        **selection.metadata,
                        "artifact_paths": {
                            **selection.metadata.get("artifact_paths", {}),
                            "recovery_playbook_selection": str(selection_path),
                        },
                    }
                }
            )
            self.artifact_store.save_recovery_playbook_selection(case_id, selection)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    db=db,
                    selection=selection,
                    file_path=selection_path,
                )

            if gov is not None:
                gov.emit_completed(
                    case_id=case_id,
                    message=f"Recovery playbook selection completed for case {case_id}",
                    metadata={
                        "project_id": project_id,
                        "stage": normalized_stage.value,
                        "case_status": case_status,
                        "selected_playbooks": [p.playbook_id for p in selection.selected_playbooks],
                        "requires_human_review": selection.requires_human_review,
                        "artifact_path": str(selection_path),
                    },
                )

            return selection
        except Exception as exc:
            if db is not None:
                db.rollback()
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Recovery playbook selection failed: {exc}",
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
        stage: InterventionStage | str,
        case_status: str,
        policy_decision: Optional[InterventionPolicyDecision] = None,
    ) -> RecoveryPlaybookSelection:
        """Select whitelisted manual playbooks from a policy decision."""

        normalized_stage = self._normalize_stage(stage)
        decision = policy_decision or self._load_policy_decision(case_id)

        playbook_entry = PLAYBOOK_LIBRARY.get(
            (normalized_stage, decision.decision_type),
            PLAYBOOK_LIBRARY.get(
                (InterventionStage.UNKNOWN, InterventionDecisionType.MONITOR_ONLY),
                {"playbooks": [], "manual_next_steps": []},
            ),
        )
        selected_playbooks = [
            RecoveryPlaybookRef.model_validate(playbook)
            for playbook in playbook_entry.get("playbooks", [])
        ]
        manual_next_steps = [str(step) for step in playbook_entry.get("manual_next_steps", [])]

        if decision.decision_type == InterventionDecisionType.MONITOR_ONLY and not manual_next_steps:
            manual_next_steps = [
                "Keep the case blocked for monitoring only and wait for human review before any manual follow-up.",
            ]

        return RecoveryPlaybookSelection(
            case_id=case_id,
            project_id=project_id,
            stage=normalized_stage,
            case_status=case_status,
            source_policy_decision={
                "intervention_policy_decision": decision.metadata.get("artifact_paths", {}).get(
                    "intervention_policy_decision"
                ),
                "decision_type": decision.decision_type.value,
            },
            selected_playbooks=selected_playbooks,
            manual_next_steps=manual_next_steps,
            disallowed_actions=list(DEFAULT_DISALLOWED_ACTIONS),
            rationale=(
                f"{decision.decision_type.value} was classified for {normalized_stage.value}; "
                "the selector surfaces only whitelisted manual next steps and keeps execution disabled."
            ),
            requires_human_review=decision.requires_human_review,
            metadata={
                "decision_type": decision.decision_type.value,
                "approved_recovery_actions": list(decision.approved_recovery_actions),
                "selector_boundary": "advisory_only",
            },
        )

    def _load_policy_decision(self, case_id: int) -> InterventionPolicyDecision:
        decision = self.artifact_store.load_intervention_policy_decision(
            case_id,
            InterventionPolicyDecision,
        )
        if decision is None:
            raise FileNotFoundError(
                f"Canonical intervention policy decision is missing for case {case_id}; cannot select playbooks."
            )
        return decision

    @staticmethod
    def _normalize_stage(stage: InterventionStage | str) -> InterventionStage:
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
        selection: RecoveryPlaybookSelection,
        file_path: Path,
    ) -> None:
        relative_path = f"case_{case_id}/intervention/recovery_playbook_selection.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.RECOVERY_PLAYBOOK_SELECTION.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.RECOVERY_PLAYBOOK_SELECTION.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = {
            "selected_playbooks": [playbook.playbook_id for playbook in selection.selected_playbooks],
            "requires_human_review": selection.requires_human_review,
            **selection.metadata,
        }
        artifact.size_bytes = file_path.stat().st_size if file_path.exists() else None
        db.add(artifact)
        db.commit()
