"""API tests for the operator approval acknowledgement surface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.dependencies import build_operator_identity_provider
from apps.api.main import app
from apps.api.routes import operator_approval as operator_approval_route
from configs.settings import Settings
from core.domain.enums import ArtifactType
from core.domain.models import Artifact, Case, Project
from core.storage.artifact_store import ArtifactStore
from core.storage.database import get_db
from services.intervention import (
    InterventionPolicyService,
    InterventionService,
    OperatorApprovalDecision,
    RecoveryPlaybookSelector,
)
from services.runner import RunnerService


@pytest.fixture
def client(db_session, tmp_path):
    store = ArtifactStore(tmp_path / "artifacts")
    runner = RunnerService(db_session=db_session)
    runner._artifact_store = store
    original_provider = getattr(app.state, "operator_identity_provider", None)
    original_provider_mode = getattr(app.state, "operator_identity_provider_mode", None)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[operator_approval_route.get_runner_service] = lambda: runner
    yield TestClient(app), store, runner
    app.dependency_overrides.clear()
    app.state.operator_identity_provider = original_provider
    app.state.operator_identity_provider_mode = original_provider_mode


def _create_case(db_session, *, status: str = "needs_review"):
    project = Project(name=f"API Operator Project {status}", description="operator approval api tests")
    db_session.add(project)
    db_session.flush()
    case = Case(project_id=project.id, name="API Operator Case", status=status)
    db_session.add(case)
    db_session.commit()
    db_session.refresh(project)
    db_session.refresh(case)
    return project, case


def _seed_recovery_playbook_selection(
    *,
    db_session,
    store: ArtifactStore,
    case_id: int,
    project_id: int,
    stage: str = "objective_validation",
    case_status: str = "needs_review",
):
    intervention = InterventionService(artifact_store=store)
    bundle = intervention.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage=stage,
        case_status=case_status,
        db=db_session,
    )
    policy = InterventionPolicyService(artifact_store=store)
    decision = policy.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage=stage,
        case_status=case_status,
        db=db_session,
        intervention_bundle=bundle,
    )
    selector = RecoveryPlaybookSelector(artifact_store=store)
    selector.run_governed(
        case_id=case_id,
        project_id=project_id,
        stage=stage,
        case_status=case_status,
        db=db_session,
        policy_decision=decision,
    )


def test_valid_approval_submission_creates_operator_approval_artifact(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "accept_manual_guidance",
            "notes": "Operator accepts the manual guidance and will coordinate offline.",
            "acknowledged_by": "operator@example.com",
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)
    assert persisted is not None
    assert data["success"] is True
    assert data["recorded"] is True
    assert data["operator_decision"] == "accept_manual_guidance"
    assert data["acknowledged_by"] == "operator@example.com"
    assert data["operator_identity"]["display_name"] == "operator@example.com"
    assert data["operator_identity"]["source"] == "operator_approval_api"
    assert data["operator_identity"]["method"] == "legacy_string_input"
    assert data["canonical_artifact_path"] == str(
        store.get_operator_approval_decision_path(case.id)
    )
    assert data["source_recovery_playbook_selection"]["recovery_playbook_selection"] == str(
        store.get_recovery_playbook_selection_path(case.id)
    )
    assert persisted.acknowledged_by == "operator@example.com"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.display_name == "operator@example.com"
    assert persisted.operator_identity.source == "operator_approval_api"
    assert persisted.metadata["artifact_paths"]["operator_approval_decision"] == str(
        store.get_operator_approval_decision_path(case.id)
    )


def test_request_state_trusted_identity_path_is_used(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )
    app.state.operator_identity_provider = build_operator_identity_provider(Settings())

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "accept_manual_guidance",
            "notes": "Use request.state trusted identity.",
        },
        headers={
            "X-Authenticated-User-Id": "gateway-user-17",
            "X-Authenticated-Display-Name": "Gateway Operator",
            "X-Authenticated-Identifier": "gateway.operator@example.com",
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert persisted is not None
    assert data["acknowledged_by"] == "Gateway Operator"
    assert data["operator_identity"]["user_id"] == "gateway-user-17"
    assert data["operator_identity"]["source"] == "gateway_request_state"
    assert data["decision_summary"]["provenance_source"] == "gateway_request_state"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.method == "gateway_identity_provider"
    assert persisted.operator_identity.metadata["trusted_context_channel"] == "gateway_headers"


def test_configured_provider_path_works(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )
    app.state.operator_identity_provider = build_operator_identity_provider(
        Settings(
            operator_identity_provider_mode="gateway_headers",
            operator_identity_gateway_user_id_header="X-Gateway-User",
            operator_identity_gateway_display_name_header="X-Gateway-Name",
            operator_identity_gateway_identifier_header="X-Gateway-Identifier",
            operator_identity_gateway_default_source="staging_gateway",
            operator_identity_gateway_default_method="staging_gateway_provider",
        )
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "accept_manual_guidance",
            "notes": "Use configured gateway provider.",
        },
        headers={
            "X-Gateway-User": "staging-user-9",
            "X-Gateway-Name": "Staging Operator",
            "X-Gateway-Identifier": "staging.operator@example.com",
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert persisted is not None
    assert data["acknowledged_by"] == "Staging Operator"
    assert data["operator_identity"]["user_id"] == "staging-user-9"
    assert data["operator_identity"]["source"] == "staging_gateway"
    assert data["operator_identity"]["method"] == "staging_gateway_provider"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.identifier == "staging.operator@example.com"
    assert persisted.operator_identity.metadata["provider_mode"] == "gateway_headers"


def test_request_state_json_provider_mode_works(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )
    app.state.operator_identity_provider_mode = "request_state_json"
    app.state.operator_identity_provider = build_operator_identity_provider(
        Settings(
            operator_identity_provider_mode="request_state_json",
            operator_identity_request_state_json_header="X-Session-Context",
            operator_identity_request_state_json_default_source="gateway_session_context",
            operator_identity_request_state_json_default_method="request_state_json_provider",
        )
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "accept_manual_guidance",
            "notes": "Use structured gateway session context.",
        },
        headers={
            "X-Session-Context": json.dumps(
                {
                    "operator_identity": {
                        "user_id": "session-user-42",
                        "display_name": "Session Operator",
                        "identifier": "session.operator@example.com",
                        "metadata": {
                            "session_id": "sess-42",
                            "gateway": "edge-gw",
                        },
                    }
                }
            )
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert persisted is not None
    assert data["acknowledged_by"] == "Session Operator"
    assert data["operator_identity"]["user_id"] == "session-user-42"
    assert data["operator_identity"]["source"] == "gateway_session_context"
    assert data["operator_identity"]["method"] == "request_state_json_provider"
    assert data["decision_summary"]["provenance_source"] == "gateway_session_context"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.identifier == "session.operator@example.com"
    assert persisted.operator_identity.metadata["provider_mode"] == "request_state_json"
    assert (
        persisted.operator_identity.metadata["trusted_context_channel"]
        == "gateway_structured_context_header"
    )
    assert persisted.operator_identity.metadata["session_id"] == "sess-42"


def test_header_fallback_path_still_works(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "monitor_only",
            "notes": "Fallback to trusted operator headers.",
        },
        headers={
            "X-Operator-User-Id": "header-user-11",
            "X-Operator-Display-Name": "Header Operator",
            "X-Operator-Identifier": "header.operator@example.com",
            "X-Operator-Identity-Source": "trusted_request_context",
            "X-Operator-Auth-Method": "header_identity_adapter",
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert persisted is not None
    assert data["acknowledged_by"] == "Header Operator"
    assert data["operator_identity"]["user_id"] == "header-user-11"
    assert data["operator_identity"]["method"] == "header_identity_adapter"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.source == "trusted_request_context"


def test_structured_operator_identity_is_persisted(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "monitor_only",
            "notes": "Monitor for another shift before manual intervention.",
            "acknowledged_by": "ops-oncall@example.com",
            "operator_identity": {
                "user_id": "u-2048",
                "display_name": "Ops Oncall",
                "source": "slack_handoff",
                "method": "structured_api_submission",
                "metadata": {"team": "cfd-ops"},
            },
        },
    )

    assert response.status_code == 200
    data = response.json()
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert persisted is not None
    assert data["operator_identity"]["user_id"] == "u-2048"
    assert data["operator_identity"]["display_name"] == "Ops Oncall"
    assert data["operator_identity"]["source"] == "slack_handoff"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.user_id == "u-2048"
    assert persisted.operator_identity.display_name == "Ops Oncall"
    assert persisted.operator_identity.metadata["team"] == "cfd-ops"


def test_repeated_approval_updates_reuse_canonical_record(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )

    first = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "defer",
            "notes": "Waiting for day-shift review.",
            "acknowledged_by": "operator-a@example.com",
        },
    )
    second = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "request_escalation",
            "notes": "Escalation requested after follow-up review.",
            "operator_identity": {
                "user_id": "operator-b",
                "display_name": "Operator B",
                "identifier": "operator-b@example.com",
                "source": "operator_approval_api",
                "method": "structured_api_submission",
            },
        },
    )

    assert first.status_code == 200
    assert second.status_code == 200
    artifact_count = (
        db_session.query(Artifact)
        .filter(
            Artifact.case_id == case.id,
            Artifact.artifact_type == ArtifactType.OPERATOR_APPROVAL_DECISION.value,
        )
        .count()
    )
    persisted = store.load_operator_approval_decision(case.id, OperatorApprovalDecision)

    assert artifact_count == 1
    assert first.json()["canonical_artifact_path"] == second.json()["canonical_artifact_path"]
    assert persisted is not None
    assert persisted.operator_decision.value == "request_escalation"
    assert persisted.acknowledged_by == "Operator B"
    assert persisted.operator_identity is not None
    assert persisted.operator_identity.user_id == "operator-b"
    assert persisted.operator_identity.identifier == "operator-b@example.com"
    assert persisted.metadata["artifact_paths"]["operator_approval_decision"] == str(
        store.get_operator_approval_decision_path(case.id)
    )


def test_invalid_decision_type_is_rejected(client, db_session):
    client_obj, store, _runner = client
    project, case = _create_case(db_session)
    _seed_recovery_playbook_selection(
        db_session=db_session,
        store=store,
        case_id=case.id,
        project_id=project.id,
    )

    response = client_obj.post(
        f"/api/v1/cases/{case.id}/operator-approval",
        json={
            "stage": "objective_validation",
            "operator_decision": "execute_recovery_now",
            "notes": "This should not validate.",
            "acknowledged_by": "operator@example.com",
        },
    )

    assert response.status_code == 422
    assert not store.get_operator_approval_decision_path(case.id).exists()
