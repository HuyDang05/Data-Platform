"""Server-owned identity for ``/api/management/v1`` (opt-in ``local_token`` mode).

In ``development_headers`` mode (the default) the gateway keeps trusting ``X-Principal-ID``,
``X-Roles`` and ``X-Organization-ID`` from the client, which is only safe because the API binds to
127.0.0.1. In ``local_token`` mode every management request must carry the local bearer token
(the same opaque credential ``LocalAccessPolicy`` already verifies for the v2 and knowledge APIs)
and the identity becomes server-owned:

* ``X-Principal-ID`` is replaced by the configured principal;
* ``X-Roles`` may only *narrow* the configured role ceiling (an admin ceiling allows any role);
  a request naming no allowed role is refused with 403;
* ``X-Organization-ID`` must be one of the configured organizations (when any is configured).

The route handlers are unchanged: they keep reading the same headers, now rewritten here.

In ``accounts`` mode a signed-in account owns the identity (session token from ``/auth/login``):
principal, role and organization come from the account, and commands the administrator did not
grant to the role are refused with 403 ``FEATURE_LOCKED`` (see ``access/features.py``).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal
from uuid import uuid4

from fastapi.security import HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from data_platform.foundation.api.security import LocalAccessPolicy
from data_platform.layer5_management.m01_management_gateway.access.features import feature_for
from data_platform.layer5_management.m01_management_gateway.access.grant import (
    grant_feature,
    release_feature,
)
from data_platform.layer5_management.m01_management_gateway.access.store import (
    AccessControlError,
    AccessControlStore,
)
from data_platform.shared.kernel.errors import PlatformError

MANAGEMENT_PREFIX = "/api/management/v1"
ADMIN_ROLES = frozenset({"PLATFORM_ADMIN", "ADMINISTRATOR"})
IdentityMode = Literal["development_headers", "local_token", "accounts"]
# Reachable without a session: the sign-in form and the mode probe of the web app.
PUBLIC_PATHS = frozenset({"/auth/config", "/auth/login"})


def allowed_roles(requested: Iterable[str], ceiling: Iterable[str]) -> tuple[str, ...]:
    """The requested roles the ceiling grants (an admin ceiling grants every role); with no
    requested role, the whole ceiling."""
    ceiling_set = frozenset(item.strip() for item in ceiling if item.strip())
    wanted = [item.strip() for item in requested if item.strip()]
    if not wanted:
        return tuple(sorted(ceiling_set))
    if ceiling_set & ADMIN_ROLES:
        return tuple(dict.fromkeys(wanted))
    return tuple(dict.fromkeys(role for role in wanted if role in ceiling_set))


def _problem(status: int, code: str, detail: str, request: Request) -> JSONResponse:
    correlation = request.headers.get("X-Correlation-ID") or str(uuid4())
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"urn:data-platform:problem:{code.lower()}",
            "title": "Management request failed",
            "status": status,
            "code": code,
            "detail": detail,
            "correlation_id": correlation,
        },
    )


class ManagementIdentityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, *, settings: object) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = self._settings
        mode = getattr(settings, "management_identity_mode", "development_headers")
        path = request.url.path
        if not path.startswith(MANAGEMENT_PREFIX) or path[len(MANAGEMENT_PREFIX) :] in PUBLIC_PATHS:
            return await call_next(request)
        if mode == "accounts":
            return await self._accounts(request, call_next)
        if mode != "local_token":
            return await call_next(request)
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        credentials = (
            HTTPAuthorizationCredentials(scheme=scheme, credentials=token)
            if scheme.lower() == "bearer" and token
            else None
        )
        try:
            LocalAccessPolicy(settings).authenticate(credentials)  # type: ignore[arg-type]
        except PlatformError:
            return _problem(
                401, "AUTHENTICATION_REQUIRED", "a valid bearer token is required", request
            )
        organizations = tuple(getattr(settings, "management_v1_organization_ids", ()))
        organization = request.headers.get("X-Organization-ID", "").strip()
        if organizations and organization and organization not in organizations:
            return _problem(403, "MANAGEMENT_FORBIDDEN", "organization is not granted", request)
        roles = allowed_roles(
            request.headers.get("X-Roles", "").split(","),
            getattr(settings, "management_v1_roles", ()),
        )
        if not roles:
            return _problem(403, "MANAGEMENT_FORBIDDEN", "requested roles are not granted", request)
        principal = str(getattr(settings, "management_v1_principal_id", "local-operator"))
        rewritten = [
            (name, value)
            for name, value in request.scope["headers"]
            if name.lower() not in {b"x-principal-id", b"x-roles", b"authorization"}
        ]
        rewritten += [
            (b"x-principal-id", principal.encode()),
            (b"x-roles", ",".join(roles).encode()),
        ]
        if organizations and not organization:
            rewritten.append((b"x-organization-id", organizations[0].encode()))
        request.scope["headers"] = rewritten
        return await call_next(request)

    async def _accounts(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Signed-in account owns the identity; the admin's feature matrix guards commands."""
        store = getattr(request.app.state, "access_control", None)
        if not isinstance(store, AccessControlStore):
            return _problem(
                503, "ACCOUNTS_NOT_PROVISIONED", "management accounts are not configured", request
            )
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            return _problem(401, "AUTHENTICATION_REQUIRED", "sign in to continue", request)
        try:
            account, _ = store.resolve(token.strip())
        except AccessControlError as error:
            return _problem(error.status_code, error.code, error.detail, request)
        relative = request.url.path[len(MANAGEMENT_PREFIX) :]
        feature = feature_for(request.method, relative)
        if feature is not None and feature not in store.features_for(account.role):
            return _problem(
                403,
                "FEATURE_LOCKED",
                "this feature is locked for your role by the platform administrator",
                request,
            )
        rewritten = [
            (name, value)
            for name, value in request.scope["headers"]
            if name.lower()
            not in {b"x-principal-id", b"x-roles", b"x-organization-id", b"authorization"}
        ]
        rewritten += [
            (b"x-principal-id", account.username.encode()),
            (b"x-roles", account.role.encode()),
            (b"x-organization-id", account.organization_id.encode()),
        ]
        request.scope["headers"] = rewritten
        request.state.management_account = account
        if feature is None:
            return await call_next(request)
        grant = grant_feature(feature)
        try:
            return await call_next(request)
        finally:
            release_feature(grant)


__all__ = ["PUBLIC_PATHS", "ManagementIdentityMiddleware", "allowed_roles"]
