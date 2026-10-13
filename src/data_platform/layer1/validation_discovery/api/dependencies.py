"""Map trusted authentication headers to application context."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Header

from ..application.models import AccessContext


def access_context(
    organization_id: Annotated[str, Header(alias="X-Organization-Id")],
    principal_id: Annotated[str, Header(alias="X-Principal-Id")],
    roles: Annotated[str, Header(alias="X-Roles")],
    request_id: Annotated[UUID, Header(alias="X-Request-Id")],
    correlation_id: Annotated[UUID, Header(alias="X-Correlation-Id")],
    audience: Annotated[str, Header(alias="X-Audience")] = "management",
) -> AccessContext:
    return AccessContext(
        organization_id,
        principal_id,
        frozenset(item.strip() for item in roles.split(",") if item.strip()),
        audience,
        request_id,
        correlation_id,
    )


def idempotency_key(value: Annotated[str, Header(alias="Idempotency-Key")]) -> str:
    if not 1 <= len(value) <= 128:
        raise ValueError("invalid idempotency key")
    return value
