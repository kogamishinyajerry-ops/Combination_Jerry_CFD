"""Read-only aggregation service for the intervention workflow artifact chain."""

from __future__ import annotations

from typing import Callable, Optional, Type

from pydantic import BaseModel

from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .schemas import (
    EscalationReport,
    FailureAttributionReport,
    InterventionBrief,
    InterventionPolicyDecision,
    InterventionWorkflowArtifact,
    InterventionWorkflowSnapshot,
    InterventionWorkflowVisibility,
    OperatorApprovalDecision,
    RecoveryPlaybookSelection,
    RecoveryRecommendation,
)


class InterventionWorkflowService:
    """Load and aggregate canonical intervention artifacts without mutating state."""

    def __init__(self, *, artifact_store: Optional[ArtifactStore] = None) -> None:
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for workflow reads."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def get_case_workflow(
        self,
        *,
        case_id: int,
        visibility: InterventionWorkflowVisibility | str = InterventionWorkflowVisibility.FULL,
    ) -> InterventionWorkflowSnapshot:
        """Return a read-only intervention workflow snapshot for one case."""

        normalized_visibility = self._normalize_visibility(visibility)
        artifact_specs: list[tuple[str, Callable[[int], object], Type[BaseModel], Callable[[int], object]]] = [
            (
                "intervention_brief",
                self.artifact_store.get_intervention_brief_path,
                InterventionBrief,
                self.artifact_store.load_intervention_brief,
            ),
            (
                "failure_attribution_report",
                self.artifact_store.get_failure_attribution_report_path,
                FailureAttributionReport,
                self.artifact_store.load_failure_attribution_report,
            ),
            (
                "recovery_recommendation",
                self.artifact_store.get_recovery_recommendation_path,
                RecoveryRecommendation,
                self.artifact_store.load_recovery_recommendation,
            ),
            (
                "escalation_report",
                self.artifact_store.get_escalation_report_path,
                EscalationReport,
                self.artifact_store.load_escalation_report,
            ),
            (
                "intervention_policy_decision",
                self.artifact_store.get_intervention_policy_decision_path,
                InterventionPolicyDecision,
                self.artifact_store.load_intervention_policy_decision,
            ),
            (
                "recovery_playbook_selection",
                self.artifact_store.get_recovery_playbook_selection_path,
                RecoveryPlaybookSelection,
                self.artifact_store.load_recovery_playbook_selection,
            ),
            (
                "operator_approval_decision",
                self.artifact_store.get_operator_approval_decision_path,
                OperatorApprovalDecision,
                self.artifact_store.load_operator_approval_decision,
            ),
        ]

        artifacts: dict[str, InterventionWorkflowArtifact] = {}
        existing_artifacts: list[str] = []
        missing_artifacts: list[str] = []
        loaded_payloads: dict[str, BaseModel] = {}

        for artifact_name, path_getter, model_class, loader in artifact_specs:
            artifact_path = path_getter(case_id)
            loaded = loader(case_id, model_class)
            if loaded is None:
                missing_artifacts.append(artifact_name)
                artifacts[artifact_name] = InterventionWorkflowArtifact(
                    artifact_name=artifact_name,
                    present=False,
                    artifact_path=str(artifact_path),
                )
                continue

            existing_artifacts.append(artifact_name)
            loaded_payloads[artifact_name] = loaded
            shaped_payload, redacted_fields = self._shape_artifact_payload(
                artifact_name=artifact_name,
                payload=loaded.model_dump(mode="json"),
                visibility=normalized_visibility,
            )
            artifacts[artifact_name] = InterventionWorkflowArtifact(
                artifact_name=artifact_name,
                present=True,
                artifact_path=str(artifact_path),
                visibility=normalized_visibility,
                redacted_fields=redacted_fields,
                report_type=getattr(loaded, "report_type", None),
                payload=shaped_payload,
            )

        latest_operator_decision_summary = None
        latest_operator_provenance_summary = None
        operator_decision = loaded_payloads.get("operator_approval_decision")
        if isinstance(operator_decision, OperatorApprovalDecision):
            latest_operator_provenance_summary = self._build_operator_provenance_summary(
                operator_decision,
                visibility=normalized_visibility,
            )
            latest_operator_decision_summary = self._build_operator_decision_summary(
                operator_decision,
                provenance_summary=latest_operator_provenance_summary,
                visibility=normalized_visibility,
            )

        human_review_required = self._resolve_human_review_required(loaded_payloads)

        return InterventionWorkflowSnapshot(
            case_id=case_id,
            visibility=normalized_visibility,
            existing_artifacts=existing_artifacts,
            missing_artifacts=missing_artifacts,
            artifacts=artifacts,
            latest_operator_decision_summary=latest_operator_decision_summary,
            latest_operator_provenance_summary=latest_operator_provenance_summary,
            human_review_required=human_review_required,
        )

    @staticmethod
    def _normalize_visibility(
        visibility: InterventionWorkflowVisibility | str,
    ) -> InterventionWorkflowVisibility:
        if isinstance(visibility, InterventionWorkflowVisibility):
            return visibility
        try:
            return InterventionWorkflowVisibility(str(visibility).strip().lower())
        except ValueError:
            return InterventionWorkflowVisibility.FULL

    def _shape_artifact_payload(
        self,
        *,
        artifact_name: str,
        payload: dict[str, object],
        visibility: InterventionWorkflowVisibility,
    ) -> tuple[dict[str, object], list[str]]:
        if visibility != InterventionWorkflowVisibility.REDACTED:
            return payload, []
        if artifact_name != "operator_approval_decision":
            return payload, []
        return self._redact_operator_approval_payload(payload)

    def _redact_operator_approval_payload(
        self,
        payload: dict[str, object],
    ) -> tuple[dict[str, object], list[str]]:
        shaped = dict(payload)
        redacted_fields = ["acknowledged_by"]
        if shaped.get("acknowledged_by"):
            shaped["acknowledged_by"] = "[redacted]"

        raw_identity = shaped.get("operator_identity")
        if isinstance(raw_identity, dict):
            shaped["operator_identity"] = self._redact_operator_identity_payload(raw_identity)
            redacted_fields.extend(
                [
                    "operator_identity.user_id",
                    "operator_identity.display_name",
                    "operator_identity.identifier",
                    "operator_identity.metadata",
                ]
            )
        return shaped, redacted_fields

    def _build_operator_decision_summary(
        self,
        operator_decision: OperatorApprovalDecision,
        *,
        provenance_summary: dict[str, object],
        visibility: InterventionWorkflowVisibility,
    ) -> dict[str, object]:
        if visibility == InterventionWorkflowVisibility.REDACTED:
            return {
                "operator_decision": operator_decision.operator_decision.value,
                "notes": operator_decision.notes,
                "acknowledged_by": "[redacted]" if operator_decision.acknowledged_by else None,
                "acknowledged_at": operator_decision.acknowledged_at.isoformat(),
                "source_recovery_playbook_selection": operator_decision.source_recovery_playbook_selection,
                "provenance_source": provenance_summary.get("provenance_source"),
                "provenance_method": provenance_summary.get("provenance_method"),
                "operator_identity": (
                    self._redact_operator_identity_payload(
                        operator_decision.operator_identity.model_dump(mode="json")
                    )
                    if operator_decision.operator_identity is not None
                    else None
                ),
                "provenance_redacted": True,
            }

        return {
            "operator_decision": operator_decision.operator_decision.value,
            "notes": operator_decision.notes,
            "acknowledged_by": operator_decision.acknowledged_by,
            "acknowledged_at": operator_decision.acknowledged_at.isoformat(),
            "source_recovery_playbook_selection": operator_decision.source_recovery_playbook_selection,
            "provenance_source": provenance_summary.get("provenance_source"),
            "provenance_method": provenance_summary.get("provenance_method"),
            "operator_identity": (
                operator_decision.operator_identity.model_dump(mode="json")
                if operator_decision.operator_identity is not None
                else None
            ),
            "provenance_redacted": False,
        }

    @staticmethod
    def _redact_operator_identity_payload(payload: dict[str, object]) -> dict[str, object]:
        shaped = dict(payload)
        if shaped.get("user_id") is not None:
            shaped["user_id"] = "[redacted]"
        if shaped.get("display_name") is not None:
            shaped["display_name"] = "[redacted]"
        if shaped.get("identifier") is not None:
            shaped["identifier"] = "[redacted]"
        if "metadata" in shaped:
            shaped["metadata"] = {"redacted": True}
        return shaped

    @staticmethod
    def _build_operator_provenance_summary(
        operator_decision: OperatorApprovalDecision,
        *,
        visibility: InterventionWorkflowVisibility,
    ) -> dict[str, object]:
        if visibility == InterventionWorkflowVisibility.REDACTED:
            if operator_decision.operator_identity is not None:
                return {
                    "acknowledged_by": "[redacted]" if operator_decision.acknowledged_by else None,
                    "provenance_source": operator_decision.operator_identity.source,
                    "provenance_method": operator_decision.operator_identity.method,
                    "display_name": "[redacted]"
                    if operator_decision.operator_identity.display_name
                    else None,
                    "identifier": "[redacted]"
                    if operator_decision.operator_identity.identifier
                    else None,
                    "user_id": "[redacted]" if operator_decision.operator_identity.user_id else None,
                    "source": operator_decision.operator_identity.source,
                    "method": operator_decision.operator_identity.method,
                    "metadata": {"redacted": True},
                    "provenance_redacted": True,
                }

            return {
                "acknowledged_by": "[redacted]" if operator_decision.acknowledged_by else None,
                "provenance_source": "legacy_acknowledgement",
                "provenance_method": "legacy_string_input",
                "display_name": "[redacted]" if operator_decision.acknowledged_by else None,
                "identifier": "[redacted]" if operator_decision.acknowledged_by else None,
                "source": "legacy_acknowledgement",
                "method": "legacy_string_input",
                "metadata": {"redacted": True},
                "provenance_redacted": True,
            }

        if operator_decision.operator_identity is not None:
            return {
                "acknowledged_by": operator_decision.acknowledged_by,
                "provenance_source": operator_decision.operator_identity.source,
                "provenance_method": operator_decision.operator_identity.method,
                **operator_decision.operator_identity.model_dump(mode="json"),
                "provenance_redacted": False,
            }

        return {
            "acknowledged_by": operator_decision.acknowledged_by,
            "provenance_source": "legacy_acknowledgement",
            "provenance_method": "legacy_string_input",
            "display_name": operator_decision.acknowledged_by,
            "identifier": operator_decision.acknowledged_by,
            "source": "legacy_acknowledgement",
            "method": "legacy_string_input",
            "metadata": {},
            "provenance_redacted": False,
        }

    @staticmethod
    def _resolve_human_review_required(loaded_payloads: dict[str, BaseModel]) -> bool:
        operator_decision = loaded_payloads.get("operator_approval_decision")
        if isinstance(operator_decision, OperatorApprovalDecision):
            return operator_decision.requires_human_review

        playbook_selection = loaded_payloads.get("recovery_playbook_selection")
        if isinstance(playbook_selection, RecoveryPlaybookSelection):
            return playbook_selection.requires_human_review

        policy_decision = loaded_payloads.get("intervention_policy_decision")
        if isinstance(policy_decision, InterventionPolicyDecision):
            return policy_decision.requires_human_review

        intervention_brief = loaded_payloads.get("intervention_brief")
        if isinstance(intervention_brief, InterventionBrief):
            return intervention_brief.escalation_required

        return False
