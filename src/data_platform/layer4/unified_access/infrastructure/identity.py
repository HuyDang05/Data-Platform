"""Adapter from server-owned request identity to the M01 domain principal."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import Request
from fastapi.security import HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from data_platform.foundation.api.security import LocalAccessConfiguration, LocalAccessPolicy
from data_platform.shared.kernel.errors import PlatformError

from ..domain.errors import AccessDenied
from ..domain.requests import VerifiedPrincipal


class ServerIdentity(Protocol):
    principal_id: str
    organization_id: str
    roles: tuple[str, ...]
    scopes: tuple[str, ...]


class RequestContextIdentityAdapter:
    async def verify(self, credential: object) -> VerifiedPrincipal:
        state = getattr(credential, "state", credential)
        identity = getattr(state, "verified_principal", None)
        if identity is None:
            raise AccessDenied("verified principal is required")
        return VerifiedPrincipal(
            principal_id=str(identity.principal_id),
            organization_id=str(identity.organization_id),
            roles=tuple(identity.roles),
            scopes=tuple(identity.scopes),
        )


@dataclass(frozen=True, slots=True)
class ServerVerifiedPrincipal:
    principal_id: str
    organization_id: str
    roles: tuple[str, ...]
    scopes: tuple[str, ...]


class UnifiedAccessPrincipalMiddleware(BaseHTTPMiddleware):
    """Local deployment identity for ``/api/knowledge/v1``.

    Every caller with a valid local bearer token gets the same configured roles and knowledge
    organization (demo deployment). Layer 5 sign-in replaces exactly this step: derive the
    principal id, roles and organization from the signed-in user instead of settings.
    """

    def __init__(
        self,
        app: object,
        *,
        settings: LocalAccessConfiguration,
        roles: tuple[str, ...] = (),
        scopes: tuple[str, ...] = (),
        organization_id: str | None = None,
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._settings = settings
        self._roles = roles
        self._scopes = scopes
        # The knowledge tenant may differ from the platform tenant (one data organization).
        self._organization_id = organization_id

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path.startswith("/api/knowledge/v1"):
            raw = request.headers.get("Authorization", "")
            scheme, _, token = raw.partition(" ")
            if scheme.lower() == "bearer" and token:
                try:
                    principal_id = LocalAccessPolicy(self._settings).authenticate(
                        HTTPAuthorizationCredentials(scheme=scheme, credentials=token)
                    )
                except PlatformError:
                    principal_id = None
                if principal_id is not None:
                    request.state.verified_principal = ServerVerifiedPrincipal(
                        principal_id=principal_id,
                        organization_id=self._organization_id or self._settings.tenant_id,
                        roles=self._roles,
                        scopes=self._scopes,
                    )
        return await call_next(request)


__all__ = [
    "RequestContextIdentityAdapter",
    "ServerIdentity",
    "ServerVerifiedPrincipal",
    "UnifiedAccessPrincipalMiddleware",
]
