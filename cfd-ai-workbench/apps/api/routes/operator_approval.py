"""Operator approval API routes for governed advisory acknowledgement."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from apps.api.dependencies import get_trusted_operator_identity
from core.storage.database import get_db
from services.intervention import (
    InterventionStage,
    OperatorDecisionType,
    OperatorIdentityProvenance,
)
from services.runner import RunnerService


router = APIRouter(prefix="/cases", tags=["operator-approval"])
logger = logging.getLogger(__name__)


class OperatorApprovalRequest(BaseModel):
    """Request body for recording an operator approval decision."""

    stage: InterventionStage = Field(description="Intervention stage associated with the approval")
    operator_decision: OperatorDecisionType = Field(
        description="Explicit non-executing operator acknowledgement decision",
    )
    notes: Optional[str] = Field(default=None, description="Optional operator notes")
    acknowledged_by: Optional[str] = Field(
        default=None,
        description="Lightweight operator identity or provenance string",
    )
    operator_identity: Optional[OperatorIdentityProvenance] = Field(
        default=None,
        description="Structured operator identity and provenance metadata",
    )


class OperatorApprovalResponse(BaseModel):
    """Response after persisting an operator approval decision."""

    success: bool
    recorded: bool
    case_id: int
    stage: str
    operator_decision: str
    notes: Optional[str] = None
    acknowledged_by: Optional[str] = None
    operator_identity: Optional[OperatorIdentityProvenance] = None
    acknowledged_at: datetime
    canonical_artifact_path: str
    source_recovery_playbook_selection: dict[str, Optional[str]] = Field(default_factory=dict)
    requires_human_review: bool
    decision_summary: dict[str, Any] = Field(default_factory=dict)


_runner_service: Optional[RunnerService] = None


def get_runner_service() -> RunnerService:
    """Get or create runner service instance."""
    global _runner_service
    if _runner_service is None:
        _runner_service = RunnerService()
    return _runner_service


@router.post("/{case_id}/operator-approval", response_model=OperatorApprovalResponse)
async def record_operator_approval(
    case_id: int,
    request: OperatorApprovalRequest,
    db: Session = Depends(get_db),
    service: RunnerService = Depends(get_runner_service),
    trusted_operator_identity: Optional[OperatorIdentityProvenance] = Depends(
        get_trusted_operator_identity
    ),
):
    """
    Record an explicit operator acknowledgement decision.

    This endpoint is strictly advisory-only:
    - it records acknowledgement provenance
    - it persists a canonical operator approval artifact
    - it does not execute recovery
    - it does not modify physics-critical configuration
    - it does not bypass QA gates
    """

    try:
        decision = service.record_operator_approval(
            case_id=case_id,
            db=db,
            stage=request.stage.value,
            operator_decision=request.operator_decision.value,
            notes=request.notes,
            acknowledged_by=request.acknowledged_by,
            operator_identity=_resolve_operator_identity_payload(
                request=request,
                trusted_operator_identity=trusted_operator_identity,
            ),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Failed to record operator approval for case %s", case_id)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to record operator approval: {exc}",
        ) from exc

    artifact_path = decision.metadata.get("artifact_paths", {}).get("operator_approval_decision")
    return OperatorApprovalResponse(
        success=True,
        recorded=True,
        case_id=decision.case_id,
        stage=decision.stage.value,
        operator_decision=decision.operator_decision.value,
        notes=decision.notes,
        acknowledged_by=decision.acknowledged_by,
        operator_identity=decision.operator_identity,
        acknowledged_at=decision.acknowledged_at,
        canonical_artifact_path=str(artifact_path),
        source_recovery_playbook_selection=decision.source_recovery_playbook_selection,
        requires_human_review=decision.requires_human_review,
        decision_summary={
            "operator_decision": decision.operator_decision.value,
            "requires_human_review": decision.requires_human_review,
            "advisory_only": True,
            "state_transition_applied": False,
            "acknowledged_by": decision.acknowledged_by,
            "acknowledged_at": decision.acknowledged_at.isoformat(),
            "operator_identity": (
                decision.operator_identity.model_dump(mode="json")
                if decision.operator_identity is not None
                else None
            ),
            "provenance_source": (
                decision.operator_identity.source if decision.operator_identity is not None else None
            ),
            "provenance_method": (
                decision.operator_identity.method if decision.operator_identity is not None else None
            ),
        },
    )


def _build_manual_operator_identity_payload(request: OperatorApprovalRequest) -> Optional[dict[str, Any]]:
    if request.operator_identity is not None:
        payload = request.operator_identity.model_dump(mode="json")
        if not payload.get("source"):
            payload["source"] = "operator_approval_api"
        if not payload.get("method"):
            payload["method"] = "structured_api_submission"
        if not payload.get("display_name") and request.acknowledged_by:
            payload["display_name"] = request.acknowledged_by
        if not payload.get("identifier") and request.acknowledged_by:
            payload["identifier"] = request.acknowledged_by
        return payload

    if request.acknowledged_by:
        return {
            "display_name": request.acknowledged_by,
            "identifier": request.acknowledged_by,
            "source": "operator_approval_api",
            "method": "legacy_string_input",
            "metadata": {},
        }

    return None


def _resolve_operator_identity_payload(
    *,
    request: OperatorApprovalRequest,
    trusted_operator_identity: Optional[OperatorIdentityProvenance],
) -> Optional[dict[str, Any]]:
    manual_payload = _build_manual_operator_identity_payload(request)
    if trusted_operator_identity is None:
        return manual_payload

    payload = trusted_operator_identity.model_dump(mode="json")
    if manual_payload is not None:
        if not payload.get("display_name"):
            payload["display_name"] = manual_payload.get("display_name")
        if not payload.get("identifier"):
            payload["identifier"] = manual_payload.get("identifier")
        if not payload.get("user_id"):
            payload["user_id"] = manual_payload.get("user_id")
        payload["metadata"] = {
            **(manual_payload.get("metadata") or {}),
            **(payload.get("metadata") or {}),
            "provenance_mode": "trusted_request_context",
            "manual_fallback_used": True,
        }
    else:
        payload["metadata"] = {
            **(payload.get("metadata") or {}),
            "provenance_mode": "trusted_request_context",
            "manual_fallback_used": False,
        }
    return payload
