"""Sign-in and access-control routes (``accounts`` identity mode).

There is no registration route: accounts are internal and provisioned by the administrator.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, ConfigDict, Field

from data_platform.layer5_management.m01_management_gateway.access.features import ADMIN_ROLES
from data_platform.layer5_management.m01_management_gateway.access.store import (
    AccessControlError,
    AccessControlStore,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(_Body):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class RoleFeaturesRequest(_Body):
    role_features: dict[str, list[str]]
    expected_revision: int | None = None


class AccountUpdateRequest(_Body):
    role: str | None = None
    enabled: bool | None = None
    display_name: str | None = Field(default=None, max_length=80)
    expected_revision: int | None = None


class PasswordRequest(_Body):
    password: str = Field(min_length=1, max_length=256)


def _mode(request: Request) -> str:
    settings = getattr(getattr(request.app.state, "container", None), "settings", None)
    return str(getattr(settings, "management_identity_mode", "development_headers"))


def _store(request: Request) -> AccessControlStore:
    store = getattr(request.app.state, "access_control", None)
    if _mode(request) != "accounts" or not isinstance(store, AccessControlStore):
        raise GatewayUnavailable("ACCOUNTS_DISABLED", "sign-in is not enabled on this gateway", 404)
    return store


def _failure(error: AccessControlError) -> GatewayUnavailable:
    return GatewayUnavailable(error.code, error.detail, error.status_code)


def _admin(principal_id: str, roles: str) -> str:
    if not {item.strip() for item in roles.split(",")} & ADMIN_ROLES:
        raise GatewayUnavailable(
            "MANAGEMENT_FORBIDDEN", "only the platform administrator manages access", 403
        )
    return principal_id


def _profile(store: AccessControlStore, request: Request) -> dict[str, Any]:
    account = getattr(request.state, "management_account", None)
    if account is None:
        raise GatewayUnavailable("AUTHENTICATION_REQUIRED", "sign in to continue", 401)
    return {
        "username": account.username,
        "display_name": account.display_name,
        "role": account.role,
        "organization_id": account.organization_id,
        "is_admin": account.is_admin,
        "features": sorted(store.features_for(account.role)),
        "revision": store.revision,
    }


def register_access_routes(router: APIRouter) -> None:
    @router.get("/auth/config")
    def auth_config(request: Request) -> dict[str, Any]:
        mode = _mode(request)
        return {
            "mode": mode,
            "sign_in_required": mode == "accounts",
            "accounts_ready": isinstance(
                getattr(request.app.state, "access_control", None), AccessControlStore
            ),
        }

    @router.post("/auth/login")
    def login(request: Request, body: LoginRequest) -> dict[str, Any]:
        store = _store(request)
        try:
            account, session = store.authenticate(body.username, body.password)
        except AccessControlError as error:
            raise _failure(error) from None
        return {
            "access_token": session.token,
            "token_type": "Bearer",
            "expires_at": session.expires_at.isoformat(),
            "account": {
                "username": account.username,
                "display_name": account.display_name,
                "role": account.role,
                "organization_id": account.organization_id,
                "is_admin": account.is_admin,
                "features": sorted(store.features_for(account.role)),
                "revision": store.revision,
            },
        }

    @router.get("/auth/me")
    def me(request: Request) -> dict[str, Any]:
        return _profile(_store(request), request)

    @router.post("/auth/logout", status_code=204)
    def logout(request: Request) -> None:
        # Tokens are stateless; the web app discards its copy. Nothing is persisted here.
        _store(request)

    @router.get("/access-control")
    def access_control(
        request: Request,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        store = _store(request)
        _admin(principal_id, roles)
        return store.snapshot()

    @router.put("/access-control/role-features")
    def set_role_features(
        request: Request,
        body: RoleFeaturesRequest,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        store = _store(request)
        actor = _admin(principal_id, roles)
        try:
            return store.set_role_features(
                body.role_features, expected_revision=body.expected_revision, actor=actor
            )
        except AccessControlError as error:
            raise _failure(error) from None

    @router.post("/access-control/accounts/{username}")
    def update_account(
        request: Request,
        username: str,
        body: AccountUpdateRequest,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        store = _store(request)
        actor = _admin(principal_id, roles)
        try:
            return store.update_account(
                username,
                role=body.role,
                enabled=body.enabled,
                display_name=body.display_name,
                expected_revision=body.expected_revision,
                actor=actor,
            )
        except AccessControlError as error:
            raise _failure(error) from None

    @router.post("/access-control/accounts/{username}/password")
    def set_password(
        request: Request,
        username: str,
        body: PasswordRequest,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        store = _store(request)
        actor = _admin(principal_id, roles)
        try:
            return store.set_password(username, body.password, actor=actor)
        except AccessControlError as error:
            raise _failure(error) from None


__all__ = ["register_access_routes"]
