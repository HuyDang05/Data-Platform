"""``local_token`` mode makes the /api/management/v1 identity server-owned.

Regression: the gateway trusted ``X-Roles`` from any caller, so anyone reaching the API could
claim ADMINISTRATOR (only the 127.0.0.1 bind protected it).
"""

from dataclasses import dataclass, field
from typing import Literal

from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from data_platform.layer5_management.m01_management_gateway.common.identity import (
    ManagementIdentityMiddleware,
    allowed_roles,
)

TOKEN = "t" * 40


@dataclass
class _Secret:
    value: str

    def get_secret_value(self) -> str:
        return self.value


@dataclass
class _Settings:
    management_identity_mode: Literal["development_headers", "local_token"] = "local_token"
    management_v1_principal_id: str = "local-operator"
    management_v1_roles: tuple[str, ...] = ("OPERATOR", "AUDITOR")
    management_v1_organization_ids: tuple[str, ...] = ("thesis-org",)
    environment_id: str = "dev"
    tenant_id: str = "tenant-development"
    _token: str = field(default=TOKEN)

    def development_token(self) -> _Secret:
        return _Secret(self._token)


def _client(settings: _Settings) -> TestClient:
    app = FastAPI()
    app.add_middleware(ManagementIdentityMiddleware, settings=settings)

    @app.get("/api/management/v1/echo")
    def echo(
        principal: str = Header(alias="X-Principal-ID"),
        roles: str = Header(alias="X-Roles"),
        organization: str = Header(default="", alias="X-Organization-ID"),
    ) -> dict[str, str]:
        return {"principal": principal, "roles": roles, "organization": organization}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return TestClient(app)


def _headers(**extra: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {TOKEN}",
        "X-Principal-ID": "attacker",
        "X-Organization-ID": "thesis-org",
        **extra,
    }


def test_development_headers_mode_keeps_the_client_identity() -> None:
    client = _client(_Settings(management_identity_mode="development_headers"))
    body = client.get(
        "/api/management/v1/echo",
        headers={"X-Principal-ID": "p", "X-Roles": "ADMINISTRATOR"},
    ).json()
    assert body["principal"] == "p" and body["roles"] == "ADMINISTRATOR"


def test_a_missing_or_wrong_token_is_rejected() -> None:
    client = _client(_Settings())
    assert client.get("/api/management/v1/echo", headers={"X-Roles": "OPERATOR"}).status_code == 401
    wrong = {**_headers(X_Roles="OPERATOR"), "Authorization": "Bearer nope"}
    response = client.get("/api/management/v1/echo", headers=wrong)
    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"
    assert client.get("/health").status_code == 200  # other routes are untouched


def test_the_principal_is_server_owned_and_roles_only_narrow() -> None:
    client = _client(_Settings())
    body = client.get("/api/management/v1/echo", headers=_headers(**{"X-Roles": "AUDITOR"})).json()
    assert body == {"principal": "local-operator", "roles": "AUDITOR", "organization": "thesis-org"}
    escalated = client.get(
        "/api/management/v1/echo", headers=_headers(**{"X-Roles": "ADMINISTRATOR"})
    )
    assert escalated.status_code == 403 and escalated.json()["code"] == "MANAGEMENT_FORBIDDEN"
    mixed = client.get(
        "/api/management/v1/echo", headers=_headers(**{"X-Roles": "ADMINISTRATOR,OPERATOR"})
    ).json()
    assert mixed["roles"] == "OPERATOR"  # the escalating part is dropped


def test_an_ungranted_organization_is_refused() -> None:
    client = _client(_Settings())
    headers = _headers(**{"X-Roles": "OPERATOR", "X-Organization-ID": "other-org"})
    assert client.get("/api/management/v1/echo", headers=headers).status_code == 403


def test_role_ceiling_rules() -> None:
    assert allowed_roles(["OPERATOR"], ["PLATFORM_ADMIN"]) == ("OPERATOR",)
    assert allowed_roles([], ["OPERATOR", "AUDITOR"]) == ("AUDITOR", "OPERATOR")
    assert allowed_roles(["PLATFORM_ADMIN"], ["OPERATOR"]) == ()
