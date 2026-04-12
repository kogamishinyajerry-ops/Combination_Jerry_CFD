"""Deterministic stub adapter for advisory intervention artifacts."""

from __future__ import annotations

from typing import Any, Dict, Iterable, Optional

from services.intervention.adapters.base import BaseInterventionAdapter
from services.intervention.schemas import (
    EscalationReport,
    FailureAttributionReport,
    FailureEvidence,
    InterventionArtifactBundle,
    InterventionBrief,
    InterventionContext,
    InterventionRequest,
    InterventionStage,
    RecoveryActionRecommendation,
    RecoveryRecommendation,
)


class StubInterventionAdapter(BaseInterventionAdapter):
    """Deterministic placeholder intervention adapter for the architecture skeleton."""

    adapter_name = "stub"

    _PRIMARY_FAILURE_MODE = {
        InterventionStage.PREFLIGHT: "runtime_readiness_failure",
        InterventionStage.MESH_VALIDATION: "mesh_quality_failure",
        InterventionStage.NUMERICS_VALIDATION: "numerical_stability_failure",
        InterventionStage.PHYSICS_VALIDATION: "physical_plausibility_failure",
        InterventionStage.OBJECTIVE_VALIDATION: "objective_mismatch_failure",
        InterventionStage.UNKNOWN: "manual_review_required",
    }

    _STAGE_TO_REPORT_KEY = {
        InterventionStage.PREFLIGHT: "preflight_report",
        InterventionStage.MESH_VALIDATION: "mesh_validation_report",
        InterventionStage.NUMERICS_VALIDATION: "numerics_validation_report",
        InterventionStage.PHYSICS_VALIDATION: "physics_validation_report",
        InterventionStage.OBJECTIVE_VALIDATION: "objective_validation_report",
    }

    _GUARDRAILS = [
        "Do not modify physics-critical OpenFOAM files directly from intervention output.",
        "Do not bypass QA gates or mark a blocked case as passed without deterministic evidence.",
        "Use only approved, deterministic recovery playbooks or human-reviewed follow-up actions.",
    ]

    def build_artifacts(
        self,
        *,
        request: InterventionRequest,
        context: InterventionContext,
    ) -> InterventionArtifactBundle:
        report_key, stage_report = self._select_stage_report(request.stage, context)
        summary = self._summarize_report(stage_report)
        primary_failure_mode = self._PRIMARY_FAILURE_MODE.get(
            request.stage,
            self._PRIMARY_FAILURE_MODE[InterventionStage.UNKNOWN],
        )
        evidence = self._collect_evidence(report_key, stage_report)
        contributing_factors = self._collect_contributing_factors(stage_report, evidence)
        blocking_failures = self._extract_blocking_failures(stage_report)
        warnings_count = self._extract_warnings_count(stage_report)
        missing_context = stage_report is None
        trigger_reason = (
            request.trigger_reason
            or self._build_trigger_reason(request.stage, blocking_failures, warnings_count, missing_context)
        )
        escalation_required = blocking_failures > 0 or missing_context or request.case_status == "needs_review"

        brief = InterventionBrief(
            case_id=request.case_id,
            project_id=request.project_id,
            stage=request.stage,
            case_status=request.case_status,
            trigger_reason=trigger_reason,
            consumed_artifacts=context.consumed_artifacts,
            summary=summary,
            blocking_failures=blocking_failures,
            warnings_count=warnings_count,
            escalation_required=escalation_required,
            metadata={
                "adapter": self.adapter_name,
                "available_reports": context.available_reports,
                "primary_context_artifact": report_key,
            },
        )
        failure_attribution = FailureAttributionReport(
            case_id=request.case_id,
            project_id=request.project_id,
            stage=request.stage,
            case_status=request.case_status,
            primary_failure_mode=primary_failure_mode,
            attribution_summary=self._build_attribution_summary(
                request.stage,
                summary,
                missing_context,
            ),
            contributing_factors=contributing_factors,
            evidence=evidence,
            blocking_failures=blocking_failures,
            warnings_count=warnings_count,
            metadata={
                "adapter": self.adapter_name,
                "source_artifact": report_key,
                "context_missing": missing_context,
            },
        )
        recovery_recommendation = RecoveryRecommendation(
            case_id=request.case_id,
            project_id=request.project_id,
            stage=request.stage,
            case_status=request.case_status,
            recommendation_summary=self._build_recommendation_summary(
                request.stage,
                missing_context,
                blocking_failures,
            ),
            can_attempt_recovery=not missing_context,
            requires_human_review=escalation_required,
            recommended_actions=self._build_recommendations(request.stage),
            guardrails=list(self._GUARDRAILS),
            metadata={
                "adapter": self.adapter_name,
                "source_artifact": report_key,
            },
        )
        escalation_report = EscalationReport(
            case_id=request.case_id,
            project_id=request.project_id,
            stage=request.stage,
            case_status=request.case_status,
            escalation_required=escalation_required,
            escalation_summary=self._build_escalation_summary(
                request.stage,
                summary,
                missing_context,
            ),
            blocking_reasons=contributing_factors[:3],
            operator_handoff=self._build_operator_handoff(request.stage, missing_context),
            consumed_artifacts=context.consumed_artifacts,
            metadata={
                "adapter": self.adapter_name,
                "available_reports": context.available_reports,
                "context_missing": missing_context,
            },
        )
        return InterventionArtifactBundle(
            brief=brief,
            failure_attribution=failure_attribution,
            recovery_recommendation=recovery_recommendation,
            escalation_report=escalation_report,
        )

    def _select_stage_report(
        self,
        stage: InterventionStage,
        context: InterventionContext,
    ) -> tuple[str, Optional[Dict[str, Any]]]:
        preferred_key = self._STAGE_TO_REPORT_KEY.get(stage)
        if preferred_key is not None:
            preferred_report = getattr(context, preferred_key)
            if preferred_report is not None:
                return preferred_key, preferred_report

        for key in (
            "preflight_report",
            "mesh_validation_report",
            "numerics_validation_report",
            "physics_validation_report",
            "objective_validation_report",
        ):
            report = getattr(context, key)
            if report is not None and report.get("can_proceed") is False:
                return key, report

        if preferred_key is not None:
            return preferred_key, getattr(context, preferred_key)
        return "unknown", None

    def _summarize_report(self, report: Optional[Dict[str, Any]]) -> str:
        if report is None:
            return "Intervention triggered without a structured QA report; deterministic escalation was generated from the requested stage alone."

        summary = report.get("summary", {})
        total_checks = summary.get("total_checks", 0)
        passed = summary.get("passed", 0)
        warnings = summary.get("warnings", 0)
        failed = summary.get("failed", 0)
        blocking_failures = report.get("blocking_failures", 0)
        return (
            f"QA context shows {blocking_failures} blocking failures across {total_checks} checks "
            f"({passed} passed, {warnings} warnings, {failed} failed)."
        )

    def _collect_evidence(
        self,
        report_key: str,
        report: Optional[Dict[str, Any]],
    ) -> list[FailureEvidence]:
        if report is None:
            return [
                FailureEvidence(
                    source_artifact=report_key,
                    severity="blocking",
                    message="No structured QA report was available for deterministic intervention analysis.",
                )
            ]

        evidence: list[FailureEvidence] = []
        for check in report.get("checks", []):
            status = str(check.get("status", "")).lower()
            if status not in {"failed", "warning"}:
                continue
            evidence.append(
                FailureEvidence(
                    source_artifact=report_key,
                    check_id=check.get("check_id"),
                    status=check.get("status"),
                    severity=str(check.get("severity", "blocking")),
                    message=check.get("message", "Structured QA check failed."),
                    details=check.get("details", {}),
                )
            )
        return evidence[:5] or [
            FailureEvidence(
                source_artifact=report_key,
                severity="advisory",
                message="Structured report was present but contained no failing checks to attribute.",
            )
        ]

    def _collect_contributing_factors(
        self,
        report: Optional[Dict[str, Any]],
        evidence: Iterable[FailureEvidence],
    ) -> list[str]:
        if report is None:
            return [
                "Structured QA context was missing, so the case should be escalated for manual review.",
            ]

        factors = [item.message for item in evidence]
        warnings = report.get("warnings", [])
        factors.extend(str(warning) for warning in warnings[:2])
        return factors[:4] or [
            "The QA stage reported a blocked or review-required outcome without detailed contributing factors.",
        ]

    def _extract_blocking_failures(self, report: Optional[Dict[str, Any]]) -> int:
        if report is None:
            return 0
        return int(report.get("blocking_failures", 0))

    def _extract_warnings_count(self, report: Optional[Dict[str, Any]]) -> int:
        if report is None:
            return 0
        summary = report.get("summary", {})
        return int(summary.get("warnings", len(report.get("warnings", []))))

    def _build_trigger_reason(
        self,
        stage: InterventionStage,
        blocking_failures: int,
        warnings_count: int,
        missing_context: bool,
    ) -> str:
        if missing_context:
            return f"{stage.value} requested intervention without structured QA context."
        return (
            f"{stage.value} requires review with {blocking_failures} blocking failures "
            f"and {warnings_count} warnings."
        )

    def _build_attribution_summary(
        self,
        stage: InterventionStage,
        summary: str,
        missing_context: bool,
    ) -> str:
        if missing_context:
            return (
                f"{stage.value} did not provide a structured QA artifact, so intervention "
                "fell back to a deterministic escalation-only attribution."
            )
        return f"{stage.value} was classified through deterministic QA evidence. {summary}"

    def _build_recommendation_summary(
        self,
        stage: InterventionStage,
        missing_context: bool,
        blocking_failures: int,
    ) -> str:
        if missing_context:
            return (
                f"{stage.value} lacks enough structured context for automated recovery selection; "
                "manual review is recommended before any runtime changes."
            )
        return (
            f"{stage.value} produced {blocking_failures} blocking failures. "
            "Only whitelisted, non-physics-mutating recovery guidance is recommended."
        )

    def _build_escalation_summary(
        self,
        stage: InterventionStage,
        summary: str,
        missing_context: bool,
    ) -> str:
        if missing_context:
            return (
                f"Escalate {stage.value} because deterministic intervention did not receive "
                "structured QA evidence."
            )
        return f"Escalate {stage.value} with the attached QA evidence. {summary}"

    def _build_operator_handoff(
        self,
        stage: InterventionStage,
        missing_context: bool,
    ) -> list[str]:
        handoff = [
            f"Review the canonical {stage.value} artifact and confirm the blocking evidence.",
            "Choose only an approved deterministic recovery playbook or request manual engineering review.",
            "Do not directly edit OpenFOAM physics-critical files from intervention output.",
        ]
        if missing_context:
            handoff.insert(
                0,
                "Reconstruct or locate the missing QA artifact before attempting recovery.",
            )
        return handoff

    def _build_recommendations(
        self,
        stage: InterventionStage,
    ) -> list[RecoveryActionRecommendation]:
        recommendations = {
            InterventionStage.PREFLIGHT: [
                RecoveryActionRecommendation(
                    action_id="verify_runtime_artifacts",
                    title="Verify canonical runtime artifacts",
                    rationale="Preflight issues usually indicate missing or inconsistent case assets rather than solver physics behavior.",
                    allowed_operator_actions=[
                        "Inspect case_manifest and physics_plan artifacts.",
                        "Regenerate the case from canonical planning artifacts.",
                        "Re-run preflight after deterministic regeneration.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                ),
            ],
            InterventionStage.MESH_VALIDATION: [
                RecoveryActionRecommendation(
                    action_id="review_mesh_strategy",
                    title="Review mesh strategy inputs",
                    rationale="Mesh QA failures should route through mesh strategy and regeneration, not ad hoc mesh-file edits.",
                    allowed_operator_actions=[
                        "Inspect mesh_validation_report and mesh_strategy artifacts.",
                        "Adjust approved mesh strategy inputs.",
                        "Regenerate the case and rerun mesh validation.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                ),
            ],
            InterventionStage.NUMERICS_VALIDATION: [
                RecoveryActionRecommendation(
                    action_id="review_initialization_and_bc",
                    title="Review initialization and boundary inputs",
                    rationale="Numerics failures are often linked to initialization priors or boundary-condition intent rather than physical-model validity.",
                    allowed_operator_actions=[
                        "Inspect numerics_validation_report, bc_strategy, and initial_field_priors.",
                        "Use approved conservative runtime presets.",
                        "Regenerate the case and rerun numerics validation.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                ),
                RecoveryActionRecommendation(
                    action_id="rerun_with_deterministic_regeneration",
                    title="Rerun after deterministic regeneration",
                    rationale="A fresh deterministic regeneration helps rule out stale artifacts before deeper escalation.",
                    allowed_operator_actions=[
                        "Regenerate the case from canonical planning artifacts.",
                        "Re-run solver and numerics validation.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                ),
            ],
            InterventionStage.PHYSICS_VALIDATION: [
                RecoveryActionRecommendation(
                    action_id="review_physics_evidence",
                    title="Review physical plausibility evidence",
                    rationale="Physics failures should be explained and escalated using report evidence before any runtime change is considered.",
                    allowed_operator_actions=[
                        "Inspect physics_validation_report, mass balance, and boundary consistency outputs.",
                        "Compare forces and physical-marker evidence with prior successful runs.",
                        "Escalate to an engineer for approved recovery selection.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                ),
            ],
        }
        return recommendations.get(
            stage,
            [
                RecoveryActionRecommendation(
                    action_id="manual_review_required",
                    title="Manual review required",
                    rationale="This stage does not yet have a richer stub playbook, so operator review is the safest response.",
                    allowed_operator_actions=[
                        "Review canonical QA artifacts.",
                        "Escalate to a human engineer.",
                    ],
                    prohibited_actions=list(self._GUARDRAILS[:2]),
                )
            ],
        )
