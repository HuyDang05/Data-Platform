"""Opaque local bearer authentication and environment-scope authorization."""

from __future__ import annotations

import hmac
import re
from dataclasses import dataclass
from typing import Annotated, Protocol, cast
from uuid import UUID

from fastapi import Header, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from data_platform.foundation.application.use_cases.smoke import SmokeAccessContext
from data_platform.shared.kernel.errors import PlatformError

LOCAL_ACTOR_ID = "local-developer"
ANONYMOUS_ACTOR_ID = "anonymous"
_CONTEXT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="LocalBearer",
    bearerFormat="opaque-local-token",
    description="Runtime-generated development token loaded from a secret file.",
)


class SecretValue(Protocol):
    """Minimum secret capability accepted by the inbound access adapter."""

    def get_secret_value(self) -> str: ...


class LocalAccessConfiguration(Protocol):
    """Configuration port consumed by local authentication and scope checks."""

    @property
    def environment_id(self) -> str: ...

    @property
    def tenant_id(self) -> str: ...

    def development_token(self) -> SecretValue: ...


@dataclass(frozen=True, slots=True)
class LocalAccessPolicy:
    """Map one opaque runtime credential to a server-owned local identity."""

    settings: LocalAccessConfiguration

    def authenticate(self, credentials: HTTPAuthorizationCredentials | None) -> str:
        """Verify one opaque value and return only its server-owned actor mapping."""
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise PlatformError(
                code="AUTHENTICATION_REQUIRED",
                message="A valid local bearer token is required",
            )
        expected = self.settings.development_token().get_secret_value()
        if not hmac.compare_digest(credentials.credentials.encode(), expected.encode()):
            raise PlatformError(
                code="AUTHENTICATION_REQUIRED",
                message="A valid local bearer token is required",
            )
        return LOCAL_ACTOR_ID

    def require_context(
        self,
        *,
        environment_id: str | None,
        tenant_id: str | None,
        conceal_scope: bool,
    ) -> None:
        """Authorize the exact configured scope without probing other state."""
        valid_context = (
            environment_id is not None
            and tenant_id is not None
            and _CONTEXT_PATTERN.fullmatch(environment_id) is not None
            and _CONTEXT_PATTERN.fullmatch(tenant_id) is not None
            and environment_id == self.settings.environment_id
            and tenant_id == self.settings.tenant_id
        )
        if not valid_context:
            if conceal_scope:
                raise PlatformError(code="NOT_FOUND", message="Resource not found")
            raise PlatformError(
                code="ACCESS_DENIED",
                message="Request context is outside the local environment",
            )

    def authorize(
        self,
        credentials: HTTPAuthorizationCredentials | None,
        *,
        environment_id: str | None,
        tenant_id: str | None,
        conceal_scope: bool,
    ) -> str:
        actor_id = self.authenticate(credentials)
        self.require_context(
            environment_id=environment_id,
            tenant_id=tenant_id,
            conceal_scope=conceal_scope,
        )
        return actor_id


def require_local_access(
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
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)] = None,
) -> SmokeAccessContext:
    """Require identity plus exact environment and tenant scope before route logic."""
    settings = cast(LocalAccessConfiguration, request.app.state.settings)
    action = "smoke.read" if request.method == "GET" else "smoke.submit"
    request.state.audit_action = action
    request.state.audit_target_type = "smoke_run"
    request.state.audit_actor_id = ANONYMOUS_ACTOR_ID
    request.state.audit_environment_id = settings.environment_id
    request.state.audit_tenant_id = None
    policy = LocalAccessPolicy(settings)
    actor_id = policy.authenticate(authorization)
    request.state.audit_actor_id = actor_id
    request.state.audit_tenant_id = tenant_id
    raw_target = request.path_params.get("task_id")
    try:
        request.state.audit_target_id = UUID(str(raw_target)) if raw_target is not None else None
    except ValueError:
        request.state.audit_target_id = None
    policy.require_context(
        environment_id=environment_id,
        tenant_id=tenant_id,
        conceal_scope=request.method == "GET",
    )
    request.state.audit_environment_id = environment_id
    request.state.audit_tenant_id = tenant_id
    return SmokeAccessContext(
        environment_id=cast(str, environment_id),
        tenant_id=cast(str, tenant_id),
        actor_id=actor_id,
        correlation_id=request.state.correlation_id,
    )
