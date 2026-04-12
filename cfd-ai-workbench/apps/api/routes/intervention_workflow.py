"""Read-only API routes for the intervention workflow artifact chain."""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import (
    get_trusted_operator_identity,
    get_trusted_workflow_visibility_context,
)
from core.domain.models import Case
from core.storage.database import get_db
from services.intervention import (
    InterventionWorkflowService,
    InterventionWorkflowSnapshot,
    InterventionWorkflowVisibility,
    OperatorIdentityProvenance,
    WorkflowVisibilityContext,
    WorkflowReadAuditBreadcrumb,
)


router = APIRouter(prefix="/cases", tags=["intervention-workflow"])
logger = logging.getLogger(__name__)

_workflow_service: Optional[InterventionWorkflowService] = None


def get_workflow_service() -> InterventionWorkflowService:
    """Get or create the intervention workflow read service."""
    global _workflow_service
    if _workflow_service is None:
        _workflow_service = InterventionWorkflowService()
    return _workflow_service


def get_workflow_read_audit(
    visibility: Optional[InterventionWorkflowVisibility] = Query(
        default=None,
        description="Optional read visibility override. `redacted` is a safe downgraded view.",
    ),
    trusted_workflow_visibility_context: Optional[WorkflowVisibilityContext] = Depends(
        get_trusted_workflow_visibility_context
    ),
    trusted_operator_identity: Optional[OperatorIdentityProvenance] = Depends(
        get_trusted_operator_identity
    ),
) -> WorkflowReadAuditBreadcrumb:
    """Resolve the effective workflow visibility and explain how it was derived."""

    identity_visibility = _extract_context_visibility(trusted_operator_identity)
    default_visibility = (
        trusted_workflow_visibility_context.default_visibility
        if trusted_workflow_visibility_context is not None
        else InterventionWorkflowVisibility.FULL
    )
    max_visibility = (
        trusted_workflow_visibility_context.max_visibility
        if trusted_workflow_visibility_context is not None
        else InterventionWorkflowVisibility.FULL
    )

    capping_applied = False
    capping_reason: Optional[str] = None
    if identity_visibility == InterventionWorkflowVisibility.REDACTED:
        if default_visibility != InterventionWorkflowVisibility.REDACTED or max_visibility != InterventionWorkflowVisibility.REDACTED:
            capping_applied = True
            capping_reason = "trusted_identity_visibility_enforced"
        default_visibility = InterventionWorkflowVisibility.REDACTED
        max_visibility = InterventionWorkflowVisibility.REDACTED

    requested_visibility = visibility or default_visibility
    effective_visibility = _cap_visibility(requested_visibility, max_visibility)
    if effective_visibility != requested_visibility:
        capping_applied = True
        capping_reason = capping_reason or "trusted_max_visibility_enforced"

    trusted_context_source = (
        trusted_workflow_visibility_context.source
        if trusted_workflow_visibility_context is not None
        else "deployment_defaults"
    )
    trusted_context_method = (
        trusted_workflow_visibility_context.method
        if trusted_workflow_visibility_context is not None
        else "workflow_visibility_provider"
    )
    return WorkflowReadAuditBreadcrumb(
        requested_visibility=visibility,
        effective_visibility=effective_visibility,
        trusted_default_visibility=default_visibility,
        trusted_max_visibility=max_visibility,
        capping_applied=capping_applied,
        capping_reason=capping_reason,
        trusted_context_source=trusted_context_source,
        trusted_context_method=trusted_context_method,
        identity_visibility=identity_visibility,
        identity_context_source=(
            trusted_operator_identity.source if trusted_operator_identity is not None else None
        ),
    )


def _extract_context_visibility(
    trusted_operator_identity: Optional[OperatorIdentityProvenance],
) -> Optional[InterventionWorkflowVisibility]:
    if trusted_operator_identity is None:
        return None

    metadata = trusted_operator_identity.metadata or {}
    for key in ("workflow_visibility", "intervention_workflow_visibility", "read_visibility"):
        value = metadata.get(key)
        if value is None:
            continue
        try:
            return InterventionWorkflowVisibility(str(value).strip().lower())
        except ValueError:
            continue

    return None


def _cap_visibility(
    requested: InterventionWorkflowVisibility,
    maximum: InterventionWorkflowVisibility,
) -> InterventionWorkflowVisibility:
    if maximum == InterventionWorkflowVisibility.REDACTED:
        return InterventionWorkflowVisibility.REDACTED
    return requested


@router.get("/{case_id}/intervention-workflow", response_model=InterventionWorkflowSnapshot)
async def get_intervention_workflow(
    case_id: int,
    db: Session = Depends(get_db),
    service: InterventionWorkflowService = Depends(get_workflow_service),
    read_audit: WorkflowReadAuditBreadcrumb = Depends(get_workflow_read_audit),
):
    """
    Return the full read-only intervention workflow for a case.

    This endpoint only reads canonical artifacts:
    - no recovery execution
    - no rerun
    - no state mutation
    - no QA bypass
    """

    case = db.query(Case).filter(Case.id == case_id).first()
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")

    snapshot = service.get_case_workflow(
        case_id=case_id,
        visibility=read_audit.effective_visibility,
    )
    logger.info(
        "Intervention workflow read audit: case_id=%s effective=%s requested=%s trusted_default=%s trusted_max=%s capping_applied=%s capping_reason=%s trusted_source=%s trusted_method=%s",
        case_id,
        read_audit.effective_visibility.value,
        read_audit.requested_visibility.value if read_audit.requested_visibility is not None else None,
        read_audit.trusted_default_visibility.value,
        read_audit.trusted_max_visibility.value,
        read_audit.capping_applied,
        read_audit.capping_reason,
        read_audit.trusted_context_source,
        read_audit.trusted_context_method,
    )
    return snapshot.model_copy(update={"read_audit": read_audit})
