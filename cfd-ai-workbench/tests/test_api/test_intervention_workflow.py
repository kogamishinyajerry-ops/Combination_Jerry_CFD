"""API tests for the read-only intervention workflow surface."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from apps.api.dependencies import build_workflow_visibility_provider
from apps.api.main import app
from apps.api.routes import intervention_workflow as intervention_workflow_route
from configs.settings import Settings
from core.domain.models import Case, Project
from core.storage.artifact_store import ArtifactStore
from core.storage.database import get_db
from services.intervention import (
    InterventionPolicyService,
    InterventionService,
    OperatorIdentityProvenance,
    InterventionWorkflowService,
    OperatorApprovalService,
    OperatorDecisionType,
    RecoveryPlaybookSelector,
)


@pytest.fixture
def client(db_session, tmp_path):
    store = ArtifactStore(tmp_path / "artifacts")
    workflow_service = InterventionWorkflowService(artifact_store=store)
    original_provider = getattr(app.state, "operator_identity_provider", None)
    original_provider_mode = getattr(app.state, "operator_identity_provider_mode", None)
    original_workflow_visibility_provider = getattr(app.state, "workflow_visibility_provider", None)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[intervention_workflow_route.get_workflow_service] = lambda: workflow_service
    yield TestClient(app), store
    app.dependency_overrides.clear()
    app.state.operator_identity_provider = original_provider
    app.state.operator_identity_provider_mode = original_provider_mode
    app.state.workflow_visibility_provider = original_workflow_visibility_provider


def _create_case(db_session, *, status: str = "needs_review"):
    project = Project(name=f"Workflow API Project {status}", description="intervention workflow api tests")
    db_session.add(project)
    db_session.flush()
    case = Case(project_id=project.id, name="Workflow API Case", status=status)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(project)
    db_session.refresh(case)
    return project, case


def _seed_intervention_bundle(*, db_session, store: ArtifactStore, project_id: int, case_id: int, case_status: str):
    intervention = InterventionService(artifact_store=store)
    return intervention.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage="objective_validation",
        case_status=case_status,
        db=db_session,
    )


def _seed_policy(*, db_session, store: ArtifactStore, project_id: int, case_id: int, case_status: str):
    bundle = _seed_intervention_bundle(
        db_session=db_session,
        store=store,
        project_id=project_id,
        case_id=case_id,
        case_status=case_status,
    )
    policy = InterventionPolicyService(artifact_store=store)
    return policy.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage="objective_validation",
        case_status=case_status,
        db=db_session,
        intervention_bundle=bundle,
    )


def _seed_full_workflow(*, db_session, store: ArtifactStore, project_id: int, case_id: int, case_status: str):
    policy_decision = _seed_policy(
        db_session=db_session,
        store=store,
        project_id=project_id,
        case_id=case_id,
        case_status=case_status,
    )
    selector = RecoveryPlaybookSelector(artifact_store=store)
    selection = selector.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage="objective_validation",
        case_status=case_status,
        db=db_session,
        policy_decision=policy_decision,
    )
    approval = OperatorApprovalService(artifact_store=store)
    approval.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage="objective_validation",
        case_status=case_status,
        operator_decision=OperatorDecisionType.ACCEPT_MANUAL_GUIDANCE,
        notes="Operator accepted the guidance.",
        acknowledged_by="operator@example.com",
        operator_identity=OperatorIdentityProvenance(
            user_id="u-123",
            display_name="Operator Example",
            identifier="operator@example.com",
            source="gateway_request_state",
            method="gateway_identity_provider",
            metadata={"team": "cfd-ops"},
        ),
        db=db_session,
        recovery_playbook_selection=selection,
    )


def test_full_workflow_present(client, db_session):
    client_obj, store = client
    project, case = _create_case(db_session)
    _seed_full_workflow(
        db_session=db_session,
        store=store,
        project_id=project.id,
        case_id=case.id,
        case_status=case.status,
    )

    response = client_obj.get(f"/api/v1/cases/{case.id}/intervention-workflow")

    assert response.status_code == 200
    data = response.json()
    assert data["case_id"] == case.id
    assert data["visibility"] == "full"
    assert data["read_audit"]["effective_visibility"] == "full"
    assert data["read_audit"]["requested_visibility"] is None
    assert data["read_audit"]["trusted_default_visibility"] == "full"
    assert data["read_audit"]["trusted_max_visibility"] == "full"
    assert data["read_audit"]["capping_applied"] is False
    assert data["read_audit"]["trusted_context_source"] == "deployment_defaults"
    assert data["read_audit"]["trusted_context_method"] == "workflow_visibility_provider"
    assert set(data["existing_artifacts"]) == {
        "intervention_brief",
        "failure_attribution_report",
        "recovery_recommendation",
        "escalation_report",
        "intervention_policy_decision",
        "recovery_playbook_selection",
        "operator_approval_decision",
    }
    assert data["missing_artifacts"] == []
    assert data["latest_operator_decision_summary"]["operator_decision"] == "accept_manual_guidance"
    assert data["latest_operator_decision_summary"]["acknowledged_by"] == "operator@example.com"
    assert data["latest_operator_decision_summary"]["provenance_source"] == "gateway_request_state"
    assert data["latest_operator_decision_summary"]["operator_identity"]["user_id"] == "u-123"
    assert data["latest_operator_provenance_summary"]["display_name"] == "Operator Example"
    assert data["latest_operator_provenance_summary"]["identifier"] == "operator@example.com"
    assert data["latest_operator_provenance_summary"]["provenance_source"] == "gateway_request_state"
    assert data["latest_operator_provenance_summary"]["provenance_method"] == "gateway_identity_provider"
    assert data["human_review_required"] is True
    assert data["artifacts"]["operator_approval_decision"]["artifact_path"] == str(
        store.get_operator_approval_decision_path(case.id)
    )
    assert data["artifacts"]["operator_approval_decision"]["visibility"] == "full"


def test_trusted_read_context_can_force_redacted_and_cap_query_visibility(client, db_session):
    client_obj, store = client
    project, case = _create_case(db_session)
    _seed_full_workflow(
        db_session=db_session,
        store=store,
        project_id=project.id,
        case_id=case.id,
        case_status=case.status,
    )
    app.state.workflow_visibility_provider = build_workflow_visibility_provider(
        Settings(
            workflow_visibility_context_header="X-Workflow-Read-Context",
            workflow_visibility_default="full",
            workflow_visibility_max="full",
        )
    )

    response = client_obj.get(
        f"/api/v1/cases/{case.id}/intervention-workflow?visibility=full",
        headers={
            "X-Workflow-Read-Context": json.dumps(
                {
                    "default_visibility": "redacted",
                    "max_visibility": "redacted",
                    "source": "staging_gateway",
                    "method": "workflow_visibility_context_provider",
                }
            )
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["visibility"] == "redacted"
    assert data["read_audit"]["requested_visibility"] == "full"
    assert data["read_audit"]["effective_visibility"] == "redacted"
    assert data["read_audit"]["trusted_default_visibility"] == "redacted"
    assert data["read_audit"]["trusted_max_visibility"] == "redacted"
    assert data["read_audit"]["capping_applied"] is True
    assert data["read_audit"]["capping_reason"] == "trusted_max_visibility_enforced"
    assert data["read_audit"]["trusted_context_source"] == "staging_gateway"
    assert data["read_audit"]["trusted_context_method"] == "workflow_visibility_context_provider"
    assert data["latest_operator_decision_summary"]["acknowledged_by"] == "[redacted]"
    assert data["latest_operator_decision_summary"]["provenance_redacted"] is True
    assert data["latest_operator_decision_summary"]["operator_identity"]["user_id"] == "[redacted]"
    assert data["latest_operator_provenance_summary"]["display_name"] == "[redacted]"
    assert data["latest_operator_provenance_summary"]["identifier"] == "[redacted]"
    assert data["latest_operator_provenance_summary"]["provenance_source"] == "gateway_request_state"
    assert data["latest_operator_provenance_summary"]["provenance_method"] == "gateway_identity_provider"
    assert data["latest_operator_provenance_summary"]["provenance_redacted"] is True
    assert data["artifacts"]["operator_approval_decision"]["visibility"] == "redacted"
    assert (
        data["artifacts"]["operator_approval_decision"]["payload"]["operator_identity"]["identifier"]
        == "[redacted]"
    )
    assert "operator_identity.identifier" in data["artifacts"]["operator_approval_decision"]["redacted_fields"]


def test_partial_workflow_present(client, db_session):
    client_obj, store = client
    project, case = _create_case(db_session)
    _seed_policy(
        db_session=db_session,
        store=store,
        project_id=project.id,
        case_id=case.id,
        case_status=case.status,
    )

    response = client_obj.get(f"/api/v1/cases/{case.id}/intervention-workflow")

    assert response.status_code == 200
    data = response.json()
    assert data["visibility"] == "full"
    assert data["read_audit"]["effective_visibility"] == "full"
    assert data["read_audit"]["capping_applied"] is False
    assert "intervention_brief" in data["existing_artifacts"]
    assert "intervention_policy_decision" in data["existing_artifacts"]
    assert "recovery_playbook_selection" in data["missing_artifacts"]
    assert "operator_approval_decision" in data["missing_artifacts"]
    assert data["latest_operator_decision_summary"] is None
    assert data["latest_operator_provenance_summary"] is None
    assert data["human_review_required"] is True
    assert data["artifacts"]["recovery_playbook_selection"]["present"] is False


def test_no_workflow_artifacts_present(client, db_session):
    client_obj, store = client
    project, case = _create_case(db_session)

    response = client_obj.get(f"/api/v1/cases/{case.id}/intervention-workflow")

    assert response.status_code == 200
    data = response.json()
    assert data["visibility"] == "full"
    assert data["read_audit"]["effective_visibility"] == "full"
    assert data["read_audit"]["capping_applied"] is False
    assert data["existing_artifacts"] == []
    assert set(data["missing_artifacts"]) == {
        "intervention_brief",
        "failure_attribution_report",
        "recovery_recommendation",
        "escalation_report",
        "intervention_policy_decision",
        "recovery_playbook_selection",
        "operator_approval_decision",
    }
    assert data["latest_operator_decision_summary"] is None
    assert data["latest_operator_provenance_summary"] is None
    assert data["human_review_required"] is False
    assert data["artifacts"]["intervention_brief"]["artifact_path"] == str(
        store.get_intervention_brief_path(case.id)
    )
