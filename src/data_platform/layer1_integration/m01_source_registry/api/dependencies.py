"""Authenticated transport context mapping for M01 routes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Header, Request

from data_platform.layer1_integration.m01_source_registry.application.models import (
    AccessContext,
    CommandMetadata,
)


def access_context(
    request: Request,
    x_organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    x_principal_id: Annotated[str, Header(alias="X-Principal-ID")],
    x_roles: Annotated[str, Header(alias="X-Roles")],
    x_request_id: Annotated[UUID | None, Header(alias="X-Request-ID")] = None,
    x_correlation_id: Annotated[UUID | None, Header(alias="X-Correlation-ID")] = None,
) -> AccessContext:
    correlation = x_correlation_id or getattr(request.state, "correlation_id", None) or uuid4()
    return AccessContext(
        organization_id=x_organization_id,
        principal_id=x_principal_id,
        roles=frozenset(role.strip() for role in x_roles.split(",") if role.strip()),
        request_id=x_request_id or uuid4(),
        correlation_id=correlation,
    )


def command_metadata(
    context: AccessContext,
    *,
    idempotency_key: str,
    occurred_at: datetime,
    if_match: str | None = None,
) -> CommandMetadata:
    return CommandMetadata(context, idempotency_key, occurred_at, if_match)
