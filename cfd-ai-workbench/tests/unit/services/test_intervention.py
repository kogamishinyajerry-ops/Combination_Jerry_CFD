"""Tests for the advisory intervention service skeleton."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.domain.enums import ArtifactType, EventType
from core.domain.models import Artifact, Case, CaseEvent, Project
from core.storage.artifact_store import ArtifactStore
from services.intervention import (
    EscalationReport,
    FailureAttributionReport,
    InterventionBrief,
    InterventionDecisionType,
    InterventionPolicyDecision,
    InterventionPolicyService,
    InterventionService,
    InterventionStage,
    OperatorApprovalDecision,
    OperatorIdentityProvenance,
    OperatorApprovalService,
    OperatorDecisionType,
    RecoveryPlaybookSelection,
    RecoveryPlaybookSelector,
    RecoveryRecommendation,
)
from services.numerics_validation import (
    NumericsCheckResult,
    NumericsValidationReport,
    NumericsValidationStatus,
    NumericsValidationSummary,
)
from services.objective_validation import ObjectiveValidationReport
from services.physics_validation import (
    PhysicsCheckResult,
    PhysicsValidationReport,
    PhysicsValidationStatus,
    PhysicsValidationSummary,
)


class TestInterventionArtifactStoreHelpers:
    """ArtifactStore helper coverage for intervention artifacts."""

    def test_intervention_paths_are_canonical(self, tmp_path: Path):
        store = ArtifactStore(tmp_path / "artifacts")

        assert store.get_intervention_brief_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "intervention_brief.json"
        )
        assert store.get_failure_attribution_report_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "failure_attribution_report.json"
        )
        assert store.get_recovery_recommendation_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "recovery_recommendation.json"
        )
        assert store.get_escalation_report_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "escalation_report.json"
        )
        assert store.get_intervention_policy_decision_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "intervention_policy_decision.json"
        )
        assert store.get_recovery_playbook_selection_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "recovery_playbook_selection.json"
        )
        assert store.get_operator_approval_decision_path(10) == (
            tmp_path / "artifacts" / "case_10" / "intervention" / "operator_approval_decision.json"
        )


class TestInterventionService:
    """Integration-style tests for deterministic intervention artifacts."""

    @staticmethod
    def _create_case(db_session, *, status: str = "needs_review"):
        project = Project(
            name=f"Intervention Project {status}",
            description="intervention service tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Intervention Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(project)
        db_session.refresh(case)
        return project, case

    @staticmethod
    def _numerics_failure_report(case_id: int) -> NumericsValidationReport:
        return NumericsValidationReport(
            case_id=case_id,
            case_status="running",
            session_id=f"numerics-{case_id}",
            can_proceed=False,
            blocking_failures=2,
            summary=NumericsValidationSummary(
                total_checks=4,
                passed=1,
                warnings=1,
                failed=2,
            ),
            checks=[
                NumericsCheckResult(
                    check_id="NUMERICS-VALIDATION-DIVERGENCE",
                    title="Divergence",
                    status=NumericsValidationStatus.FAILED,
                    message="Solver diverged before convergence.",
                    details={"field": "p"},
                ),
                NumericsCheckResult(
                    check_id="NUMERICS-VALIDATION-RESIDUAL-P",
                    title="Pressure residual",
                    status=NumericsValidationStatus.FAILED,
                    message="Pressure final residual exceeded threshold.",
                    details={"final_residual": 0.1},
                ),
            ],
            warnings=["Solver completed but residual quality was unacceptable."],
        )

    @staticmethod
    def _physics_failure_report(case_id: int) -> PhysicsValidationReport:
        return PhysicsValidationReport(
            case_id=case_id,
            case_status="numerically_valid",
            session_id=f"physics-{case_id}",
            can_proceed=False,
            blocking_failures=1,
            summary=PhysicsValidationSummary(
                total_checks=5,
                passed=3,
                warnings=1,
                failed=1,
            ),
            checks=[
                PhysicsCheckResult(
                    check_id="PHYSICS-MASS-BALANCE",
                    title="Mass continuity",
                    status=PhysicsValidationStatus.FAILED,
                    message="Mass imbalance exceeded acceptable range.",
                    details={"mass_imbalance_ratio": 0.05},
                ),
            ],
            warnings=["Force coefficients were unavailable for this run."],
        )

    def test_numerics_failure_creates_intervention_artifacts(self, tmp_path: Path, db_session):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")
        store.save_numerics_validation_report(case.id, self._numerics_failure_report(case.id))

        service = InterventionService(artifact_store=store)
        service.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="numerics_validation",
            case_status=case.status,
            db=db_session,
        )

        brief = store.load_intervention_brief(case.id, InterventionBrief)
        attribution = store.load_failure_attribution_report(case.id, FailureAttributionReport)
        recommendation = store.load_recovery_recommendation(case.id, RecoveryRecommendation)
        escalation = store.load_escalation_report(case.id, EscalationReport)

        assert brief is not None
        assert attribution is not None
        assert recommendation is not None
        assert escalation is not None
        assert brief.stage == InterventionStage.NUMERICS_VALIDATION
        assert attribution.primary_failure_mode == "numerical_stability_failure"
        assert recommendation.can_attempt_recovery is True
        assert escalation.escalation_required is True

        artifacts = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type.in_(
                    [
                        ArtifactType.INTERVENTION_BRIEF.value,
                        ArtifactType.FAILURE_ATTRIBUTION_REPORT.value,
                        ArtifactType.RECOVERY_RECOMMENDATION.value,
                        ArtifactType.ESCALATION_REPORT.value,
                    ]
                ),
            )
            .all()
        )
        assert len(artifacts) == 4

    def test_physics_failure_creates_intervention_artifacts(self, tmp_path: Path, db_session):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")
        store.save_physics_validation_report(case.id, self._physics_failure_report(case.id))

        service = InterventionService(artifact_store=store)
        service.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage=InterventionStage.PHYSICS_VALIDATION,
            case_status=case.status,
            db=db_session,
        )

        brief = store.load_intervention_brief(case.id, InterventionBrief)
        attribution = store.load_failure_attribution_report(case.id, FailureAttributionReport)
        escalation = store.load_escalation_report(case.id, EscalationReport)

        assert brief is not None
        assert attribution is not None
        assert escalation is not None
        assert brief.stage == InterventionStage.PHYSICS_VALIDATION
        assert attribution.primary_failure_mode == "physical_plausibility_failure"
        assert "Mass imbalance exceeded acceptable range." in attribution.contributing_factors
        assert escalation.escalation_required is True

    def test_missing_optional_context_still_yields_deterministic_escalation_output(
        self,
        tmp_path: Path,
        db_session,
    ):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")

        service = InterventionService(artifact_store=store)
        bundle = service.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="physics_validation",
            case_status=case.status,
            db=db_session,
        )

        escalation = store.load_escalation_report(case.id, EscalationReport)
        assert escalation is not None
        assert escalation.escalation_required is True
        assert "did not receive structured QA evidence" in escalation.escalation_summary
        assert bundle.failure_attribution.metadata["context_missing"] is True


class TestInterventionPolicyService:
    """Deterministic policy-layer coverage after intervention artifacts exist."""

    @staticmethod
    def _create_case(db_session, *, status: str = "needs_review"):
        project = Project(
            name=f"Intervention Policy Project {status}",
            description="intervention policy tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Intervention Policy Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(project)
        db_session.refresh(case)
        return project, case

    def test_policy_decision_is_persisted_from_existing_intervention_bundle(
        self,
        tmp_path: Path,
        db_session,
    ):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")
        intervention = InterventionService(artifact_store=store)
        bundle = intervention.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="physics_validation",
            case_status=case.status,
            db=db_session,
        )

        policy = InterventionPolicyService(artifact_store=store)
        decision = policy.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="physics_validation",
            case_status=case.status,
            db=db_session,
            intervention_bundle=bundle,
        )

        persisted = store.load_intervention_policy_decision(case.id, InterventionPolicyDecision)
        assert persisted is not None
        assert decision.decision_type == InterventionDecisionType.ESCALATE
        assert persisted.metadata["artifact_paths"]["intervention_policy_decision"] == str(
            store.get_intervention_policy_decision_path(case.id)
        )


class TestRecoveryPlaybookSelector:
    """Deterministic recovery-playbook selection coverage after policy decisions exist."""

    @staticmethod
    def _create_case(db_session, *, status: str = "needs_review"):
        project = Project(
            name=f"Recovery Selector Project {status}",
            description="recovery selector tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Recovery Selector Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(project)
        db_session.refresh(case)
        return project, case

    def test_recovery_playbook_selection_is_persisted_from_existing_policy_decision(
        self,
        tmp_path: Path,
        db_session,
    ):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")
        intervention = InterventionService(artifact_store=store)
        bundle = intervention.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
        )

        policy = InterventionPolicyService(artifact_store=store)
        decision = policy.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
            intervention_bundle=bundle,
        )

        selector = RecoveryPlaybookSelector(artifact_store=store)
        selection = selector.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
            policy_decision=decision,
        )

        persisted = store.load_recovery_playbook_selection(case.id, RecoveryPlaybookSelection)
        assert persisted is not None
        assert selection.requires_human_review is True
        assert selection.source_policy_decision["decision_type"] == InterventionDecisionType.OPERATOR_GUIDANCE.value
        assert persisted.metadata["artifact_paths"]["recovery_playbook_selection"] == str(
            store.get_recovery_playbook_selection_path(case.id)
        )


class TestOperatorApprovalService:
    """Deterministic operator-acknowledgement coverage after playbook selection exists."""

    @staticmethod
    def _create_case(db_session, *, status: str = "needs_review"):
        project = Project(
            name=f"Operator Approval Project {status}",
            description="operator approval tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Operator Approval Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(project)
        db_session.refresh(case)
        return project, case

    def test_operator_approval_decision_is_persisted_from_existing_playbook_selection(
        self,
        tmp_path: Path,
        db_session,
    ):
        project, case = self._create_case(db_session)
        store = ArtifactStore(tmp_path / "artifacts")
        intervention = InterventionService(artifact_store=store)
        bundle = intervention.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
        )
        policy = InterventionPolicyService(artifact_store=store)
        policy_decision = policy.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
            intervention_bundle=bundle,
        )
        selector = RecoveryPlaybookSelector(artifact_store=store)
        selection = selector.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            db=db_session,
            policy_decision=policy_decision,
        )

        service = OperatorApprovalService(artifact_store=store)
        decision = service.run_governed(
            case_id=case.id,
            project_id=project.id,
            stage="objective_validation",
            case_status=case.status,
            operator_decision=OperatorDecisionType.ACCEPT_MANUAL_GUIDANCE,
            notes="Operator acknowledged the playbook and will handle manual review offline.",
            acknowledged_by="operator@example.com",
            operator_identity=OperatorIdentityProvenance(
                user_id="u-100",
                display_name="Operator Example",
                identifier="operator@example.com",
                source="unit_test",
                method="structured_seed",
                metadata={"team": "cfd-ops"},
            ),
            db=db_session,
            recovery_playbook_selection=selection,
        )

        persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)
        assert persisted is not None
        assert decision.operator_decision == OperatorDecisionType.ACCEPT_MANUAL_GUIDANCE
        assert decision.source_recovery_playbook_selection["decision_type"] == InterventionDecisionType.OPERATOR_GUIDANCE.value
        assert persisted.operator_identity is not None
        assert persisted.operator_identity.user_id == "u-100"
        assert persisted.operator_identity.display_name == "Operator Example"
        assert persisted.operator_identity.metadata["team"] == "cfd-ops"
        assert persisted.metadata["artifact_paths"]["operator_approval_decision"] == str(
            store.get_operator_approval_decision_path(case.id)
        )


class TestRunnerSideInterventionTrigger:
    """Runner integration coverage for governed intervention triggers."""

    @staticmethod
    def _create_case(db_session, *, status: str):
        project = Project(
            name=f"Runner Intervention Project {status}",
            description="runner intervention integration tests",
        )
        db_session.add(project)
        db_session.flush()
        case = Case(project_id=project.id, name="Runner Intervention Case", status=status)
        db_session.add(case)
        db_session.commit()
        db_session.refresh(project)
        db_session.refresh(case)
        return project, case

    @staticmethod
    def _import_runner_service():
        sys.modules["docker"] = MagicMock()
        sys.modules["docker.models"] = MagicMock()
        sys.modules["docker.models.containers"] = MagicMock()
        try:
            from services.runner.service import RunnerService
        finally:
            for mod in ["docker", "docker.models", "docker.models.containers"]:
                sys.modules.pop(mod, None)
        return RunnerService

    @staticmethod
    def _diverged_runtime_status() -> dict:
        return {
            "solver_started": True,
            "solver_completed": False,
            "diverged": True,
            "timeout_occurred": False,
            "interrupted": False,
            "startup_status": "running",
            "startup_messages": [],
            "errors": ["FOAM FATAL: Floating point exception"],
            "warnings": [],
        }

    @staticmethod
    def _diverged_residual_summary() -> dict:
        return {
            "convergence_hint": "diverging",
            "all_fields_converged": False,
            "total_iterations": 50,
            "total_time_steps": 0,
            "field_records": [
                {
                    "field_name": "p",
                    "initial_residual": 1e-1,
                    "final_residual": 1e2,
                    "latest_residual": 1e2,
                    "min_residual": 1e-7,
                    "max_residual": 1e3,
                    "iteration_count": 50,
                    "converged": False,
                },
            ],
        }

    @staticmethod
    def _physics_failure_runtime_status() -> dict:
        return {
            "net_mass_flow_inlet": 1.0,
            "net_mass_flow_outlet": 0.95,
            "mass_imbalance_ratio": 0.05,
            "continuity_residual": 1e-2,
            "continuity_converged": False,
            "negative_density_cells": 5,
            "negative_pressure_cells": 0,
            "supersonic_velocity_cells": 0,
            "NaN_fields": [],
            "k_below_min": 0,
            "epsilon_above_max": 0,
            "velocity_magnitude_max": 45.0,
            "velocity_magnitude_avg": 20.0,
            "all_bc_consistent": True,
            "bc_summary": {},
        }

    @staticmethod
    def _physics_failure_residual_summary() -> dict:
        return {
            "field_records": [
                {"field_name": "p", "final_residual": 1e-6, "converged": True},
                {"field_name": "U", "final_residual": 1e-6, "converged": True},
            ]
        }

    @staticmethod
    def _physics_failure_forces() -> dict:
        return {
            "Cd": 0.04,
            "Cl": 0.8,
            "Cd_final": 0.041,
            "Cl_final": 0.81,
            "Cd_avg": 0.04,
            "Cl_avg": 0.80,
        }

    @staticmethod
    def _objective_pass_specs() -> list[dict]:
        return [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            }
        ]

    @staticmethod
    def _objective_fail_specs() -> list[dict]:
        return [
            {
                "objective_id": "drag",
                "title": "Drag target",
                "metric_name": "Cd",
                "target_value": 0.02,
                "operator": "le",
                "blocking": True,
            }
        ]

    def test_needs_review_numerics_outcome_triggers_intervention_artifacts(self, tmp_path: Path, db_session):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="running")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        report = runner.run_numerics_validation(
            case_id=case.id,
            db=db_session,
            case_status="running",
            session_id=f"numerics-{case.id}",
            runtime_status=self._diverged_runtime_status(),
            residual_summary=self._diverged_residual_summary(),
        )

        db_session.refresh(case)
        brief = store.load_intervention_brief(case.id, InterventionBrief)
        attribution = store.load_failure_attribution_report(case.id, FailureAttributionReport)
        decision = store.load_intervention_policy_decision(case.id, InterventionPolicyDecision)
        selection = store.load_recovery_playbook_selection(case.id, RecoveryPlaybookSelection)
        approval = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

        assert report.can_proceed is False
        assert case.status == "needs_review"
        assert brief is not None
        assert attribution is not None
        assert decision is not None
        assert selection is not None
        assert approval is None
        assert brief.stage == InterventionStage.NUMERICS_VALIDATION
        assert attribution.primary_failure_mode == "numerical_stability_failure"
        assert decision.decision_type == InterventionDecisionType.ESCALATE
        assert selection.source_policy_decision["decision_type"] == InterventionDecisionType.ESCALATE.value
        assert len(selection.selected_playbooks) >= 1
        assert brief.metadata["artifact_paths"]["intervention_brief"] == str(
            store.get_intervention_brief_path(case.id)
        )
        assert decision.metadata["artifact_paths"]["intervention_policy_decision"] == str(
            store.get_intervention_policy_decision_path(case.id)
        )
        assert selection.metadata["artifact_paths"]["recovery_playbook_selection"] == str(
            store.get_recovery_playbook_selection_path(case.id)
        )

    def test_intervention_failure_does_not_break_numerics_validation_result(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="running")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        with patch(
            "services.intervention.service.InterventionService.run",
            side_effect=RuntimeError("intervention skeleton failure"),
        ):
            report = runner.run_numerics_validation(
                case_id=case.id,
                db=db_session,
                case_status="running",
                session_id=f"numerics-{case.id}",
                runtime_status=self._diverged_runtime_status(),
                residual_summary=self._diverged_residual_summary(),
            )

        db_session.refresh(case)
        persisted_report = store.load_numerics_validation_report(case.id, NumericsValidationReport)
        assert report.can_proceed is False
        assert persisted_report is not None
        assert case.status == "needs_review"
        assert report.metadata["artifact_paths"]["numerics_validation_report"] == str(
            store.get_numerics_validation_report_path(case.id)
        )
        assert not store.get_intervention_brief_path(case.id).exists()
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_FAILED.value,
            )
            .count()
            == 1
        )

    def test_needs_review_physics_outcome_triggers_policy_decision(self, tmp_path: Path, db_session):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="numerically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        report = runner.run_physics_validation(
            case_id=case.id,
            db=db_session,
            case_status="numerically_valid",
            session_id=f"physics-{case.id}",
            runtime_status=self._physics_failure_runtime_status(),
            residual_summary=self._physics_failure_residual_summary(),
            forces_summary=self._physics_failure_forces(),
        )

        db_session.refresh(case)
        decision = store.load_intervention_policy_decision(case.id, InterventionPolicyDecision)
        selection = store.load_recovery_playbook_selection(case.id, RecoveryPlaybookSelection)
        approval = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)
        assert report.can_proceed is False
        assert case.status == "needs_review"
        assert decision is not None
        assert selection is not None
        assert approval is None
        assert decision.stage == InterventionStage.PHYSICS_VALIDATION
        assert decision.requires_human_review is True
        assert selection.stage == InterventionStage.PHYSICS_VALIDATION
        assert selection.source_policy_decision["decision_type"] == InterventionDecisionType.ESCALATE.value

    def test_policy_failure_does_not_break_physics_validation_result(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="numerically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        with patch(
            "services.intervention.policy.InterventionPolicyService.run",
            side_effect=RuntimeError("policy classification failure"),
        ):
            report = runner.run_physics_validation(
                case_id=case.id,
                db=db_session,
                case_status="numerically_valid",
                session_id=f"physics-{case.id}",
                runtime_status=self._physics_failure_runtime_status(),
                residual_summary=self._physics_failure_residual_summary(),
                forces_summary=self._physics_failure_forces(),
            )

        db_session.refresh(case)
        persisted_report = store.load_physics_validation_report(case.id, PhysicsValidationReport)
        assert report.can_proceed is False
        assert persisted_report is not None
        assert case.status == "needs_review"
        assert report.metadata["artifact_paths"]["physics_validation_report"] == str(
            store.get_physics_validation_report_path(case.id)
        )
        assert store.get_intervention_brief_path(case.id).exists()
        assert not store.get_intervention_policy_decision_path(case.id).exists()
        assert not store.get_recovery_playbook_selection_path(case.id).exists()
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_POLICY_FAILED.value,
            )
            .count()
            == 1
        )

    def test_green_objective_path_does_not_trigger_intervention(self, tmp_path: Path, db_session):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="physically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        report = runner.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status="physically_valid",
            session_id=f"objective-{case.id}",
            forces_summary={"Cd_final": 0.015, "Cd": 0.015},
            objective_specs=self._objective_pass_specs(),
        )

        db_session.refresh(case)
        assert report.can_proceed is True
        assert case.status == "reviewed"
        assert not store.get_intervention_brief_path(case.id).exists()
        assert not store.get_intervention_policy_decision_path(case.id).exists()
        assert not store.get_recovery_playbook_selection_path(case.id).exists()
        assert not store.get_operator_approval_decision_path(case.id).exists()
        assert (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type.in_(
                    [
                        ArtifactType.INTERVENTION_BRIEF.value,
                        ArtifactType.FAILURE_ATTRIBUTION_REPORT.value,
                        ArtifactType.RECOVERY_RECOMMENDATION.value,
                        ArtifactType.ESCALATION_REPORT.value,
                    ]
                ),
            )
            .count()
            == 0
        )
        assert (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.INTERVENTION_POLICY_DECISION.value,
            )
            .count()
            == 0
        )
        assert (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.RECOVERY_PLAYBOOK_SELECTION.value,
            )
            .count()
            == 0
        )
        assert (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.OPERATOR_APPROVAL_DECISION.value,
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type.in_(
                    [
                        EventType.INTERVENTION_STARTED.value,
                        EventType.INTERVENTION_COMPLETED.value,
                        EventType.INTERVENTION_FAILED.value,
                    ]
                ),
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type.in_(
                    [
                        EventType.OPERATOR_APPROVAL_STARTED.value,
                        EventType.OPERATOR_APPROVAL_COMPLETED.value,
                        EventType.OPERATOR_APPROVAL_FAILED.value,
                    ]
                ),
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type.in_(
                    [
                        EventType.INTERVENTION_POLICY_STARTED.value,
                        EventType.INTERVENTION_POLICY_COMPLETED.value,
                        EventType.INTERVENTION_POLICY_FAILED.value,
                    ]
                ),
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type.in_(
                    [
                        EventType.RECOVERY_PLAYBOOK_SELECTION_STARTED.value,
                        EventType.RECOVERY_PLAYBOOK_SELECTION_COMPLETED.value,
                        EventType.RECOVERY_PLAYBOOK_SELECTION_FAILED.value,
                    ]
                ),
            )
            .count()
            == 0
        )

    def test_recovery_selector_failure_does_not_break_objective_validation_result(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="physically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        with patch(
            "services.intervention.recovery_selector.RecoveryPlaybookSelector.run",
            side_effect=RuntimeError("selector failure"),
        ):
            report = runner.run_objective_validation(
                case_id=case.id,
                db=db_session,
                case_status="physically_valid",
                session_id=f"objective-{case.id}",
                forces_summary={"Cd_final": 0.05, "Cd": 0.05},
                objective_specs=self._objective_fail_specs(),
            )

        db_session.refresh(case)
        persisted_report = store.load_objective_validation_report(case.id, ObjectiveValidationReport)
        assert report.can_proceed is False
        assert persisted_report is not None
        assert case.status == "needs_review"
        assert report.metadata["artifact_paths"]["objective_validation_report"] == str(
            store.get_objective_validation_report_path(case.id)
        )
        assert store.get_intervention_brief_path(case.id).exists()
        assert store.get_intervention_policy_decision_path(case.id).exists()
        assert not store.get_recovery_playbook_selection_path(case.id).exists()
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.RECOVERY_PLAYBOOK_SELECTION_FAILED.value,
            )
            .count()
            == 1
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type.in_(
                    [
                        EventType.OPERATOR_APPROVAL_STARTED.value,
                        EventType.OPERATOR_APPROVAL_COMPLETED.value,
                        EventType.OPERATOR_APPROVAL_FAILED.value,
                    ]
                ),
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_POLICY_FAILED.value,
            )
            .count()
            == 0
        )
        assert (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.RECOVERY_PLAYBOOK_SELECTION_COMPLETED.value,
            )
            .count()
            == 0
        )

    def test_repeated_objective_fail_upserts_intervention_artifacts_without_duplicate_outcome_events(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="physically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        first_report = runner.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status="physically_valid",
            session_id=f"objective-{case.id}-1",
            forces_summary={"Cd_final": 0.05, "Cd": 0.05},
            objective_specs=self._objective_fail_specs(),
        )
        second_report = runner.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status="physically_valid",
            session_id=f"objective-{case.id}-2",
            forces_summary={"Cd_final": 0.05, "Cd": 0.05},
            objective_specs=self._objective_fail_specs(),
        )

        db_session.refresh(case)
        assert first_report.can_proceed is False
        assert second_report.can_proceed is False
        assert case.status == "needs_review"

        intervention_artifact_count = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type.in_(
                    [
                        ArtifactType.INTERVENTION_BRIEF.value,
                        ArtifactType.FAILURE_ATTRIBUTION_REPORT.value,
                        ArtifactType.RECOVERY_RECOMMENDATION.value,
                        ArtifactType.ESCALATION_REPORT.value,
                    ]
                ),
            )
            .count()
        )
        assert intervention_artifact_count == 4
        policy_artifact_count = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.INTERVENTION_POLICY_DECISION.value,
            )
            .count()
        )
        assert policy_artifact_count == 1
        selector_artifact_count = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.RECOVERY_PLAYBOOK_SELECTION.value,
            )
            .count()
        )
        assert selector_artifact_count == 1
        approval_artifact_count = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.OPERATOR_APPROVAL_DECISION.value,
            )
            .count()
        )
        assert approval_artifact_count == 0

        started_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_STARTED.value,
            )
            .count()
        )
        completed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_COMPLETED.value,
            )
            .count()
        )
        failed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_FAILED.value,
            )
            .count()
        )
        assert started_count == 2
        assert completed_count == 2
        assert failed_count == 0
        policy_started_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_POLICY_STARTED.value,
            )
            .count()
        )
        policy_completed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.INTERVENTION_POLICY_COMPLETED.value,
            )
            .count()
        )
        assert policy_started_count == 2
        assert policy_completed_count == 2
        selector_started_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.RECOVERY_PLAYBOOK_SELECTION_STARTED.value,
            )
            .count()
        )
        selector_completed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.RECOVERY_PLAYBOOK_SELECTION_COMPLETED.value,
            )
            .count()
        )
        selector_failed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.RECOVERY_PLAYBOOK_SELECTION_FAILED.value,
            )
            .count()
        )
        assert selector_started_count == 2
        assert selector_completed_count == 2
        assert selector_failed_count == 0

        escalation = store.load_escalation_report(case.id, EscalationReport)
        objective_report = store.load_objective_validation_report(case.id, ObjectiveValidationReport)
        policy_decision = store.load_intervention_policy_decision(case.id, InterventionPolicyDecision)
        selection = store.load_recovery_playbook_selection(case.id, RecoveryPlaybookSelection)
        assert escalation is not None
        assert objective_report is not None
        assert policy_decision is not None
        assert selection is not None
        assert escalation.metadata["artifact_paths"]["escalation_report"] == str(
            store.get_escalation_report_path(case.id)
        )
        assert objective_report.metadata["artifact_paths"]["objective_validation_report"] == str(
            store.get_objective_validation_report_path(case.id)
        )
        assert policy_decision.decision_type == InterventionDecisionType.OPERATOR_GUIDANCE
        assert policy_decision.metadata["artifact_paths"]["intervention_policy_decision"] == str(
            store.get_intervention_policy_decision_path(case.id)
        )
        assert selection.source_policy_decision["decision_type"] == InterventionDecisionType.OPERATOR_GUIDANCE.value
        assert selection.metadata["artifact_paths"]["recovery_playbook_selection"] == str(
            store.get_recovery_playbook_selection_path(case.id)
        )

    def test_runner_can_record_operator_approval_from_existing_playbook_selection(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="physically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        runner.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status="physically_valid",
            session_id=f"objective-{case.id}",
            forces_summary={"Cd_final": 0.05, "Cd": 0.05},
            objective_specs=self._objective_fail_specs(),
        )

        approval = runner.record_operator_approval(
            case_id=case.id,
            db=db_session,
            stage="objective_validation",
            operator_decision=OperatorDecisionType.ACCEPT_MANUAL_GUIDANCE.value,
            notes="Manual review checklist accepted.",
            acknowledged_by="operator@example.com",
            operator_identity={
                "user_id": "u-200",
                "display_name": "Operator Example",
                "source": "runner_test",
                "method": "structured_runner_submission",
            },
        )

        db_session.refresh(case)
        persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)
        assert case.status == "needs_review"
        assert approval.operator_decision == OperatorDecisionType.ACCEPT_MANUAL_GUIDANCE
        assert persisted is not None
        assert persisted.acknowledged_by == "operator@example.com"
        assert persisted.operator_identity is not None
        assert persisted.operator_identity.user_id == "u-200"
        assert persisted.operator_identity.source == "runner_test"
        assert persisted.metadata["artifact_paths"]["operator_approval_decision"] == str(
            store.get_operator_approval_decision_path(case.id)
        )

    def test_repeated_operator_approval_updates_reuse_canonical_record(
        self,
        tmp_path: Path,
        db_session,
    ):
        RunnerService = self._import_runner_service()
        project, case = self._create_case(db_session, status="physically_valid")
        store = ArtifactStore(tmp_path / "artifacts")
        runner = RunnerService(db_session=db_session)
        runner._artifact_store = store

        runner.run_objective_validation(
            case_id=case.id,
            db=db_session,
            case_status="physically_valid",
            session_id=f"objective-{case.id}",
            forces_summary={"Cd_final": 0.05, "Cd": 0.05},
            objective_specs=self._objective_fail_specs(),
        )

        first_decision = runner.record_operator_approval(
            case_id=case.id,
            db=db_session,
            stage="objective_validation",
            operator_decision=OperatorDecisionType.DEFER.value,
            notes="Waiting for operator shift handoff.",
            acknowledged_by="operator-a@example.com",
        )
        second_decision = runner.record_operator_approval(
            case_id=case.id,
            db=db_session,
            stage="objective_validation",
            operator_decision=OperatorDecisionType.REQUEST_ESCALATION.value,
            notes="Escalation requested after review.",
            operator_identity={
                "user_id": "operator-b",
                "display_name": "Operator B",
                "identifier": "operator-b@example.com",
                "source": "runner_test",
                "method": "structured_runner_submission",
            },
        )

        artifact_count = (
            db_session.query(Artifact)
            .filter(
                Artifact.case_id == case.id,
                Artifact.artifact_type == ArtifactType.OPERATOR_APPROVAL_DECISION.value,
            )
            .count()
        )
        started_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.OPERATOR_APPROVAL_STARTED.value,
            )
            .count()
        )
        completed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.OPERATOR_APPROVAL_COMPLETED.value,
            )
            .count()
        )
        failed_count = (
            db_session.query(CaseEvent)
            .filter(
                CaseEvent.case_id == case.id,
                CaseEvent.event_type == EventType.OPERATOR_APPROVAL_FAILED.value,
            )
            .count()
        )
        persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

        assert first_decision.operator_decision == OperatorDecisionType.DEFER
        assert second_decision.operator_decision == OperatorDecisionType.REQUEST_ESCALATION
        assert artifact_count == 1
        assert started_count == 2
        assert completed_count == 2
        assert failed_count == 0
        assert persisted is not None
        assert persisted.operator_decision == OperatorDecisionType.REQUEST_ESCALATION
        assert persisted.acknowledged_by == "Operator B"
        assert persisted.operator_identity is not None
        assert persisted.operator_identity.user_id == "operator-b"
        assert persisted.operator_identity.identifier == "operator-b@example.com"
        assert persisted.metadata["artifact_paths"]["operator_approval_decision"] == str(
            store.get_operator_approval_decision_path(case.id)
        )
