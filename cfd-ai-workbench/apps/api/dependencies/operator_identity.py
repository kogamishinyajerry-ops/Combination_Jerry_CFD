"""Lightweight trusted request-context extraction for operator identity provenance."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Mapping, Optional

from fastapi import Header, Request

from configs.settings import Settings
from services.intervention import (
    InterventionWorkflowVisibility,
    OperatorIdentityProvenance,
    WorkflowVisibilityContext,
)


logger = logging.getLogger(__name__)

GATEWAY_USER_ID_HEADER = "X-Authenticated-User-Id"
GATEWAY_DISPLAY_NAME_HEADER = "X-Authenticated-Display-Name"
GATEWAY_IDENTIFIER_HEADER = "X-Authenticated-Identifier"
GATEWAY_SOURCE_HEADER = "X-Authenticated-Identity-Source"
GATEWAY_METHOD_HEADER = "X-Authenticated-Auth-Method"
STRUCTURED_CONTEXT_HEADER = "X-Authenticated-Context-Json"
WORKFLOW_VISIBILITY_CONTEXT_HEADER = "X-Workflow-Read-Context"
OperatorIdentityProvider = Callable[[Request], Optional[OperatorIdentityProvenance]]
WorkflowVisibilityProvider = Callable[[Request], Optional[WorkflowVisibilityContext]]
STRUCTURED_IDENTITY_FIELDS = (
    "user_id",
    "display_name",
    "identifier",
    "source",
    "method",
    "metadata",
)


def normalize_identity_payload(
    payload: OperatorIdentityProvenance | dict[str, Any],
    *,
    adapter: str,
) -> OperatorIdentityProvenance:
    if isinstance(payload, OperatorIdentityProvenance):
        normalized = payload
    else:
        normalized = OperatorIdentityProvenance(**payload)

    metadata = dict(normalized.metadata)
    metadata.setdefault("trusted_context", True)
    metadata.setdefault("adapter", adapter)
    return normalized.model_copy(update={"metadata": metadata})


def normalize_workflow_visibility_context(
    payload: WorkflowVisibilityContext | dict[str, Any],
    *,
    adapter: str,
) -> WorkflowVisibilityContext:
    if isinstance(payload, WorkflowVisibilityContext):
        normalized = payload
    else:
        normalized = WorkflowVisibilityContext(**payload)

    metadata = dict(normalized.metadata)
    metadata.setdefault("trusted_context", True)
    metadata.setdefault("adapter", adapter)
    return normalized.model_copy(update={"metadata": metadata})


def default_request_state_operator_identity_provider(
    request: Request,
) -> Optional[OperatorIdentityProvenance]:
    """Resolve a lightweight trusted identity from upstream gateway-style headers."""

    return build_gateway_header_operator_identity_provider()(request)


def default_request_state_workflow_visibility_provider(
    request: Request,
) -> Optional[WorkflowVisibilityContext]:
    """Resolve a lightweight trusted workflow-visibility context from deployment defaults."""

    return build_workflow_visibility_provider(Settings())(request)


def build_gateway_header_operator_identity_provider(
    *,
    user_id_header: str = GATEWAY_USER_ID_HEADER,
    display_name_header: str = GATEWAY_DISPLAY_NAME_HEADER,
    identifier_header: str = GATEWAY_IDENTIFIER_HEADER,
    source_header: str = GATEWAY_SOURCE_HEADER,
    method_header: str = GATEWAY_METHOD_HEADER,
    default_source: str = "gateway_request_state",
    default_method: str = "gateway_identity_provider",
) -> OperatorIdentityProvider:
    """Build a gateway-facing trusted identity provider from deployment configuration."""

    def _provider(request: Request) -> Optional[OperatorIdentityProvenance]:
        headers = request.headers
        user_id = headers.get(user_id_header)
        display_name = headers.get(display_name_header)
        identifier = headers.get(identifier_header)
        source = headers.get(source_header)
        method = headers.get(method_header)

        if not any((user_id, display_name, identifier, source, method)):
            return None

        return normalize_identity_payload(
            OperatorIdentityProvenance(
                user_id=user_id,
                display_name=display_name,
                identifier=identifier,
                source=source or default_source,
                method=method or default_method,
                metadata={
                    "trusted_context_channel": "gateway_headers",
                    "provider_mode": "gateway_headers",
                },
            ),
            adapter="request_state_provider",
        )

    return _provider


def build_request_state_json_operator_identity_provider(
    *,
    context_header: str = STRUCTURED_CONTEXT_HEADER,
    state_key: str = "gateway_identity_context",
    identity_key: str = "operator_identity",
    default_source: str = "gateway_session_context",
    default_method: str = "request_state_json_provider",
) -> OperatorIdentityProvider:
    """Build a provider that reads one structured upstream context envelope."""

    def _provider(request: Request) -> Optional[OperatorIdentityProvenance]:
        raw_context = getattr(request.state, state_key, None)
        context_channel = "request_state_json"
        if raw_context is None and context_header:
            raw_context = request.headers.get(context_header)
            context_channel = "gateway_structured_context_header"

        parsed_context = _parse_structured_context_payload(raw_context)
        if parsed_context is None:
            return None

        identity_payload = _extract_identity_payload_from_context(
            parsed_context,
            identity_key=identity_key,
        )
        if identity_payload is None:
            return None

        metadata = dict(identity_payload.get("metadata") or {})
        metadata.setdefault("trusted_context_channel", context_channel)
        metadata.setdefault("provider_mode", "request_state_json")
        metadata.setdefault("configured_state_key", state_key)
        if context_header:
            metadata.setdefault("configured_context_header", context_header)

        identity_payload["source"] = identity_payload.get("source") or default_source
        identity_payload["method"] = identity_payload.get("method") or default_method
        identity_payload["metadata"] = metadata

        return normalize_identity_payload(
            OperatorIdentityProvenance(**identity_payload),
            adapter="request_state_provider",
        )

    return _provider


def disabled_operator_identity_provider(_request: Request) -> None:
    """Disable app-level request-state population for trusted operator identity."""

    return None


def build_workflow_visibility_provider(settings: Settings) -> WorkflowVisibilityProvider:
    """Build a lightweight trusted workflow-visibility provider from deployment settings."""

    configured_default = _normalize_visibility_value(
        getattr(settings, "workflow_visibility_default", "full"),
        fallback=InterventionWorkflowVisibility.FULL,
    )
    configured_max = _normalize_visibility_value(
        getattr(settings, "workflow_visibility_max", "full"),
        fallback=InterventionWorkflowVisibility.FULL,
    )
    context_header = getattr(settings, "workflow_visibility_context_header", WORKFLOW_VISIBILITY_CONTEXT_HEADER)
    state_key = getattr(settings, "workflow_visibility_context_state_key", "workflow_read_context")

    def _provider(request: Request) -> Optional[WorkflowVisibilityContext]:
        raw_context = getattr(request.state, state_key, None)
        context_channel = "deployment_defaults"
        if raw_context is None and context_header:
            raw_context = request.headers.get(context_header)
            context_channel = "workflow_visibility_header"

        resolved_default = configured_default
        resolved_max = configured_max
        source = "deployment_defaults"
        method = "workflow_visibility_provider"
        metadata: dict[str, Any] = {
            "configured_default_visibility": configured_default.value,
            "configured_max_visibility": configured_max.value,
        }

        parsed_context = _parse_visibility_context_payload(raw_context)
        if parsed_context is not None:
            resolved_default = _normalize_visibility_value(
                parsed_context.get("default_visibility"),
                fallback=resolved_default,
            )
            resolved_max = _normalize_visibility_value(
                parsed_context.get("max_visibility"),
                fallback=resolved_max,
            )
            source = str(parsed_context.get("source") or "gateway_workflow_read_context")
            method = str(parsed_context.get("method") or "workflow_visibility_context_provider")
            metadata.update(
                {
                    "trusted_context_channel": context_channel,
                    "configured_state_key": state_key,
                }
            )
            if context_header:
                metadata["configured_context_header"] = context_header

        resolved_default = _cap_workflow_visibility(resolved_default, resolved_max)
        return normalize_workflow_visibility_context(
            WorkflowVisibilityContext(
                default_visibility=resolved_default,
                max_visibility=resolved_max,
                source=source,
                method=method,
                metadata=metadata,
            ),
            adapter="request_state_provider",
        )

    return _provider


def build_operator_identity_provider(settings: Settings) -> OperatorIdentityProvider:
    """Build the app-level operator identity provider from deployment settings."""

    mode = str(getattr(settings, "operator_identity_provider_mode", "gateway_headers")).strip().lower()
    if mode == "disabled":
        return disabled_operator_identity_provider
    if mode == "gateway_headers":
        return build_gateway_header_operator_identity_provider(
            user_id_header=settings.operator_identity_gateway_user_id_header,
            display_name_header=settings.operator_identity_gateway_display_name_header,
            identifier_header=settings.operator_identity_gateway_identifier_header,
            source_header=settings.operator_identity_gateway_source_header,
            method_header=settings.operator_identity_gateway_method_header,
            default_source=settings.operator_identity_gateway_default_source,
            default_method=settings.operator_identity_gateway_default_method,
        )
    if mode == "request_state_json":
        return build_request_state_json_operator_identity_provider(
            context_header=settings.operator_identity_request_state_json_header,
            state_key=settings.operator_identity_request_state_json_state_key,
            identity_key=settings.operator_identity_request_state_json_identity_key,
            default_source=settings.operator_identity_request_state_json_default_source,
            default_method=settings.operator_identity_request_state_json_default_method,
        )

    logger.warning(
        "Unknown operator identity provider mode '%s'; falling back to gateway_headers.",
        mode,
    )
    return build_gateway_header_operator_identity_provider(
        user_id_header=settings.operator_identity_gateway_user_id_header,
        display_name_header=settings.operator_identity_gateway_display_name_header,
        identifier_header=settings.operator_identity_gateway_identifier_header,
        source_header=settings.operator_identity_gateway_source_header,
        method_header=settings.operator_identity_gateway_method_header,
        default_source=settings.operator_identity_gateway_default_source,
        default_method=settings.operator_identity_gateway_default_method,
    )


def _normalize_visibility_value(
    value: Any,
    *,
    fallback: InterventionWorkflowVisibility,
) -> InterventionWorkflowVisibility:
    if isinstance(value, InterventionWorkflowVisibility):
        return value
    if value is None:
        return fallback
    try:
        return InterventionWorkflowVisibility(str(value).strip().lower())
    except ValueError:
        return fallback


def _cap_workflow_visibility(
    requested: InterventionWorkflowVisibility,
    maximum: InterventionWorkflowVisibility,
) -> InterventionWorkflowVisibility:
    if maximum == InterventionWorkflowVisibility.REDACTED:
        return InterventionWorkflowVisibility.REDACTED
    return requested


def _parse_structured_context_payload(raw_context: Any) -> Optional[dict[str, Any]]:
    if raw_context is None:
        return None
    if isinstance(raw_context, OperatorIdentityProvenance):
        return raw_context.model_dump(mode="json")
    if hasattr(raw_context, "model_dump") and callable(raw_context.model_dump):
        return raw_context.model_dump(mode="json")
    if isinstance(raw_context, Mapping):
        return dict(raw_context)
    if isinstance(raw_context, str):
        try:
            loaded = json.loads(raw_context)
        except json.JSONDecodeError:
            logger.warning("Structured operator identity context was not valid JSON.")
            return None
        if isinstance(loaded, Mapping):
            return dict(loaded)
    return None


def _parse_visibility_context_payload(raw_context: Any) -> Optional[dict[str, Any]]:
    if raw_context is None:
        return None
    if isinstance(raw_context, WorkflowVisibilityContext):
        return raw_context.model_dump(mode="json")
    if hasattr(raw_context, "model_dump") and callable(raw_context.model_dump):
        dumped = raw_context.model_dump(mode="json")
        if isinstance(dumped, Mapping):
            return dict(dumped)
    if isinstance(raw_context, Mapping):
        return dict(raw_context)
    if isinstance(raw_context, str):
        stripped = raw_context.strip()
        if stripped in {InterventionWorkflowVisibility.FULL.value, InterventionWorkflowVisibility.REDACTED.value}:
            return {"default_visibility": stripped}
        try:
            loaded = json.loads(stripped)
        except json.JSONDecodeError:
            logger.warning("Structured workflow visibility context was not valid JSON.")
            return None
        if isinstance(loaded, Mapping):
            return dict(loaded)
    return None


def _extract_identity_payload_from_context(
    context_payload: Mapping[str, Any],
    *,
    identity_key: str,
) -> Optional[dict[str, Any]]:
    candidate: Any = context_payload
    if identity_key and isinstance(context_payload.get(identity_key), Mapping):
        candidate = context_payload.get(identity_key)
    elif isinstance(context_payload.get("trusted_operator_identity"), Mapping):
        candidate = context_payload.get("trusted_operator_identity")

    if isinstance(candidate, OperatorIdentityProvenance):
        return candidate.model_dump(mode="json")
    if not isinstance(candidate, Mapping):
        return None

    extracted = {key: candidate.get(key) for key in STRUCTURED_IDENTITY_FIELDS if key in candidate}
    if not any(
        extracted.get(key)
        for key in ("user_id", "display_name", "identifier", "source", "method")
    ):
        return None
    metadata = extracted.get("metadata")
    if metadata is not None and not isinstance(metadata, Mapping):
        extracted["metadata"] = {"raw_metadata": metadata}
    elif isinstance(metadata, Mapping):
        extracted["metadata"] = dict(metadata)
    else:
        extracted["metadata"] = {}
    return extracted


def get_trusted_operator_identity(
    request: Request,
    x_operator_user_id: Optional[str] = Header(default=None, alias="X-Operator-User-Id"),
    x_operator_display_name: Optional[str] = Header(default=None, alias="X-Operator-Display-Name"),
    x_operator_identifier: Optional[str] = Header(default=None, alias="X-Operator-Identifier"),
    x_operator_identity_source: Optional[str] = Header(
        default=None,
        alias="X-Operator-Identity-Source",
    ),
    x_operator_auth_method: Optional[str] = Header(
        default=None,
        alias="X-Operator-Auth-Method",
    ),
) -> Optional[OperatorIdentityProvenance]:
    """Extract a lightweight trusted operator identity from request state or headers."""

    state_identity = getattr(request.state, "trusted_operator_identity", None)
    if isinstance(state_identity, (OperatorIdentityProvenance, dict)):
        return normalize_identity_payload(state_identity, adapter="api_dependency")

    if any(
        value
        for value in (
            x_operator_user_id,
            x_operator_display_name,
            x_operator_identifier,
            x_operator_identity_source,
            x_operator_auth_method,
        )
    ):
        return normalize_identity_payload(
            OperatorIdentityProvenance(
                user_id=x_operator_user_id,
                display_name=x_operator_display_name,
                identifier=x_operator_identifier,
                source=x_operator_identity_source or "trusted_request_context",
                method=x_operator_auth_method or "header_identity_adapter",
                metadata={"trusted_context_channel": "headers"},
            ),
            adapter="api_dependency",
        )

    return None


def get_trusted_workflow_visibility_context(
    request: Request,
) -> Optional[WorkflowVisibilityContext]:
    """Extract a trusted workflow-visibility context from request state."""

    state_context = getattr(request.state, "trusted_workflow_visibility_context", None)
    if isinstance(state_context, (WorkflowVisibilityContext, dict)):
        return normalize_workflow_visibility_context(
            state_context,
            adapter="api_dependency",
        )
    return None
