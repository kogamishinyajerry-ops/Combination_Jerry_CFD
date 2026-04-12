"""Middleware helpers for populating trusted operator identity into request state."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Optional

from fastapi import Request, Response

from apps.api.dependencies.operator_identity import (
    default_request_state_operator_identity_provider,
    default_request_state_workflow_visibility_provider,
    normalize_identity_payload,
    normalize_workflow_visibility_context,
)
from services.intervention import OperatorIdentityProvenance, WorkflowVisibilityContext


logger = logging.getLogger(__name__)


async def populate_trusted_operator_identity(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Populate trusted operator identity and workflow read context into request state."""

    if getattr(request.state, "trusted_operator_identity", None) is None:
        provider = getattr(
            request.app.state,
            "operator_identity_provider",
            default_request_state_operator_identity_provider,
        )
        identity: Optional[OperatorIdentityProvenance | dict[str, Any]] = None
        try:
            if callable(provider):
                identity = provider(request)
        except Exception:
            logger.warning(
                "Trusted operator identity provider failed; continuing without request-state identity.",
                exc_info=True,
            )

        if isinstance(identity, (OperatorIdentityProvenance, dict)):
            request.state.trusted_operator_identity = normalize_identity_payload(
                identity,
                adapter="request_state_provider",
            )

    if getattr(request.state, "trusted_workflow_visibility_context", None) is None:
        provider = getattr(
            request.app.state,
            "workflow_visibility_provider",
            default_request_state_workflow_visibility_provider,
        )
        context: Optional[WorkflowVisibilityContext | dict[str, Any]] = None
        try:
            if callable(provider):
                context = provider(request)
        except Exception:
            logger.warning(
                "Trusted workflow visibility provider failed; continuing without request-state visibility context.",
                exc_info=True,
            )

        if isinstance(context, (WorkflowVisibilityContext, dict)):
            request.state.trusted_workflow_visibility_context = normalize_workflow_visibility_context(
                context,
                adapter="request_state_provider",
            )

    return await call_next(request)
