"""Local bearer access for Layer 2 HTTP. Duplicated so Layer 2 never imports Layer 1 API."""

from __future__ import annotations

import hmac
from typing import Annotated, Protocol, cast
from uuid import UUID

from fastapi import Header, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError


class SecretValue(Protocol):
    def get_secret_value(self) -> str: ...


class Layer2AccessConfiguration(Protocol):
    @property
    def environment_id(self) -> str: ...

    @property
    def tenant_id(self) -> str: ...

    def development_token(self) -> SecretValue: ...


bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="LocalBearer",
    bearerFormat="opaque-local-token",
)


def require_layer2_access(
    request: Request,
    environment_id: Annotated[
        str | None,
        Header(
            alias="X-Environment-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ] = None,
    tenant_id: Annotated[
        str | None,
        Header(
            alias="X-Tenant-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ] = None,
    correlation_header: Annotated[UUID | None, Header(alias="X-Correlation-ID")] = None,
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)] = None,
) -> AccessContext:
    del correlation_header
    settings = cast(Layer2AccessConfiguration, request.app.state.settings)
    if authorization is None or authorization.scheme.lower() != "bearer":
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED", message="A valid local bearer token is required"
        )
    expected = settings.development_token().get_secret_value()
    if not hmac.compare_digest(authorization.credentials.encode(), expected.encode()):
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED", message="A valid local bearer token is required"
        )
    valid_scope = (
        environment_id == settings.environment_id
        and tenant_id == settings.tenant_id
        and environment_id is not None
        and tenant_id is not None
    )
    if not valid_scope:
        raise PlatformError(code="NOT_FOUND", message="Resource not found")
    return AccessContext(
        environment_id=cast(str, environment_id),
        tenant_id=cast(str, tenant_id),
        actor_id="layer2-reader",
        correlation_id=getattr(request.state, "correlation_id", UUID(int=0)),
    )
