"""Sign-in, internal accounts and the administrator's per-role feature matrix (accounts mode)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Any

import pytest
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from data_platform.layer5_management.m01_management_gateway.access.features import (
    FEATURE_KEYS,
    FEATURES,
    default_role_features,
    feature_for,
)
from data_platform.layer5_management.m01_management_gateway.access.store import (
    AccessControlError,
    AccessControlStore,
    account_record,
    new_document,
    verify_password,
    write_document,
)
from data_platform.layer5_management.m01_management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5_management.m01_management_gateway.api.dependencies import _actor
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.identity import (
    ManagementIdentityMiddleware,
)

SECRET = b"s" * 64
PASSWORDS = {"admin": "Admin-pass-1", "operator": "Oper-pass-1", "reviewer": "Revi-pass-1"}


@dataclass
class _Settings:
    management_identity_mode: str = "accounts"


def _store(tmp_path: Path, now: list[float] | None = None) -> AccessControlStore:
    path = tmp_path / "access.json"
    write_document(
        path,
        new_document(
            [
                account_record(
                    "admin", "Admin", "PLATFORM_ADMIN", "thesis-org", PASSWORDS["admin"]
                ),
                account_record("operator", "Op", "OPERATOR", "thesis-org", PASSWORDS["operator"]),
                account_record("reviewer", "Rev", "REVIEWER", "thesis-org", PASSWORDS["reviewer"]),
            ]
        ),
    )
    clock = now if now is not None else [1_000_000.0]
    return AccessControlStore(path, SECRET, session_ttl_seconds=3600, clock=lambda: clock[0])


def _token(store: AccessControlStore, username: str) -> str:
    return store.authenticate(username, PASSWORDS[username])[1].token


def _app(store: AccessControlStore) -> TestClient:
    app = FastAPI()
    app.state.container = SimpleNamespace(settings=_Settings())
    app.state.access_control = store
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.add_middleware(ManagementIdentityMiddleware, settings=_Settings())

    @app.post("/api/management/v1/layer2/runs/{run_id}/actions/{action}")
    def run_action(
        run_id: str,
        action: str,
        principal: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        # The real handler's static check: OPERATOR only.
        return {"actor": _actor(principal, roles, frozenset({"OPERATOR"}))}

    @app.get("/api/management/v1/echo")
    def echo(
        principal: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, str]:
        return {"principal": principal, "roles": roles, "organization": organization}

    app.include_router(create_management_router())
    return TestClient(app)


def _bearer(token: str, **extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", **extra}


# -- catalog ----------------------------------------------------------------------------------


def test_feature_keys_are_unique_and_defaults_only_name_known_features() -> None:
    assert len(FEATURE_KEYS) == len(FEATURES)
    for features in default_role_features().values():
        assert set(features) <= FEATURE_KEYS


@pytest.mark.parametrize(
    ("method", "path", "feature"),
    [
        ("POST", "/sources", "action.sourceCreate"),
        ("POST", "/sources/abc/actions/validate", "action.sourceRun"),
        ("POST", "/layer2/runs/r1/actions/retry", "action.runControl"),
        ("DELETE", "/layer2/runs/r1", "action.runControl"),
        ("POST", "/layer2/quality-review/actions/start", "action.stageStart"),
        ("POST", "/layer2/chunking-embedding/actions/build-index", "action.stageStart"),
        ("POST", "/layer2/quality-review/review-items/x/decision", "action.m08ReviewDecision"),
        ("POST", "/knowledge/query", "action.knowledgeQuery"),
        ("GET", "/audit", "screen.audit"),
        ("GET", "/layer2/runs", None),
        ("GET", "/sources", None),
    ],
)
def test_routes_map_to_features(method: str, path: str, feature: str | None) -> None:
    assert feature_for(method, path) == feature


# -- store ------------------------------------------------------------------------------------


def test_only_hashes_are_stored_and_sign_in_issues_a_session(tmp_path: Path) -> None:
    store = _store(tmp_path)
    raw = (tmp_path / "access.json").read_text(encoding="utf-8")
    assert PASSWORDS["operator"] not in raw
    account, session = store.authenticate("operator", PASSWORDS["operator"])
    assert account.role == "OPERATOR"
    assert store.resolve(session.token)[0].username == "operator"


def test_wrong_password_is_generic_and_repeated_failures_lock_the_account(tmp_path: Path) -> None:
    now = [1_000_000.0]
    store = _store(tmp_path, now)
    for _ in range(5):
        with pytest.raises(AccessControlError) as failure:
            store.authenticate("operator", "wrong-password")
        assert failure.value.code == "INVALID_CREDENTIALS"
    with pytest.raises(AccessControlError) as locked:
        store.authenticate("operator", PASSWORDS["operator"])
    assert locked.value.status_code == 429
    now[0] += 61
    assert store.authenticate("operator", PASSWORDS["operator"])[0].username == "operator"
    with pytest.raises(AccessControlError):
        store.authenticate("nobody", "whatever-password")


def test_tampered_expired_disabled_or_reset_sessions_are_rejected(tmp_path: Path) -> None:
    now = [1_000_000.0]
    store = _store(tmp_path, now)
    token = _token(store, "operator")
    with pytest.raises(AccessControlError):
        store.resolve(token[:-2] + "xx")
    now[0] += 3601
    with pytest.raises(AccessControlError):
        store.resolve(token)
    now[0] = 1_000_000.0
    token = _token(store, "operator")
    store.set_password("operator", "New-pass-123", actor="admin")
    with pytest.raises(AccessControlError):
        store.resolve(token)
    token = store.authenticate("operator", "New-pass-123")[1].token
    store.update_account(
        "operator",
        role=None,
        enabled=False,
        display_name=None,
        expected_revision=None,
        actor="admin",
    )
    with pytest.raises(AccessControlError):
        store.resolve(token)


def test_role_feature_changes_need_the_current_revision(tmp_path: Path) -> None:
    store = _store(tmp_path)
    revision = store.revision
    store.set_role_features(
        {"REVIEWER": ["screen.quality"]}, expected_revision=revision, actor="admin"
    )
    assert store.features_for("REVIEWER") == {"screen.quality"}
    assert store.features_for("PLATFORM_ADMIN") == FEATURE_KEYS
    with pytest.raises(AccessControlError) as conflict:
        store.set_role_features({"REVIEWER": []}, expected_revision=revision, actor="admin")
    assert conflict.value.status_code == 409
    with pytest.raises(AccessControlError) as admin:
        store.set_role_features({"PLATFORM_ADMIN": []}, expected_revision=None, actor="admin")
    assert admin.value.code == "ROLE_NOT_EDITABLE"
    with pytest.raises(AccessControlError) as unknown:
        store.set_role_features({"REVIEWER": ["screen.nope"]}, expected_revision=None, actor="a")
    assert unknown.value.code == "UNKNOWN_FEATURE"


def test_the_last_administrator_cannot_lock_themself_out(tmp_path: Path) -> None:
    store = _store(tmp_path)
    for kwargs in ({"role": "OPERATOR", "enabled": None}, {"role": None, "enabled": False}):
        with pytest.raises(AccessControlError) as failure:
            store.update_account(
                "admin", display_name=None, expected_revision=None, actor="admin", **kwargs
            )
        assert failure.value.code == "SELF_LOCKOUT"
    store.update_account(
        "operator",
        role="PLATFORM_ADMIN",
        enabled=None,
        display_name=None,
        expected_revision=None,
        actor="admin",
    )
    store.update_account(
        "admin",
        role="AUDITOR",
        enabled=None,
        display_name=None,
        expected_revision=None,
        actor="operator",
    )
    with pytest.raises(AccessControlError) as last:
        store.update_account(
            "operator",
            role=None,
            enabled=False,
            display_name=None,
            expected_revision=None,
            actor="reviewer",
        )
    assert last.value.code == "LAST_ADMIN"


def test_password_hashes_verify() -> None:
    from data_platform.layer5_management.m01_management_gateway.access.store import hash_password

    encoded = hash_password("correct horse")
    assert verify_password("correct horse", encoded)
    assert not verify_password("wrong horse", encoded)
    assert not verify_password("x", "not-a-hash")


# -- middleware and routes --------------------------------------------------------------------


def test_requests_without_a_session_are_refused_except_the_sign_in_form(tmp_path: Path) -> None:
    client = _app(_store(tmp_path))
    assert client.get("/api/management/v1/echo").status_code == 401
    forged = client.get("/api/management/v1/echo", headers={"X-Roles": "PLATFORM_ADMIN"})
    assert forged.json()["code"] == "AUTHENTICATION_REQUIRED"
    config = client.get("/api/management/v1/auth/config")
    assert config.json() == {"mode": "accounts", "sign_in_required": True, "accounts_ready": True}


def test_sign_in_returns_the_profile_and_the_account_owns_the_identity(tmp_path: Path) -> None:
    client = _app(_store(tmp_path))
    bad = client.post(
        "/api/management/v1/auth/login", json={"username": "reviewer", "password": "nope"}
    )
    assert bad.status_code == 401 and bad.json()["code"] == "INVALID_CREDENTIALS"
    login = client.post(
        "/api/management/v1/auth/login",
        json={"username": "reviewer", "password": PASSWORDS["reviewer"]},
    ).json()
    assert login["account"]["role"] == "REVIEWER"
    assert "action.runControl" not in login["account"]["features"]
    echo = client.get(
        "/api/management/v1/echo",
        headers=_bearer(
            login["access_token"], **{"X-Roles": "PLATFORM_ADMIN", "X-Principal-ID": "x"}
        ),
    ).json()
    assert echo == {"principal": "reviewer", "roles": "REVIEWER", "organization": "thesis-org"}
    me = client.get("/api/management/v1/auth/me", headers=_bearer(login["access_token"])).json()
    assert me["username"] == "reviewer" and me["is_admin"] is False


def test_admin_changes_lock_and_unlock_commands_immediately(tmp_path: Path) -> None:
    store = _store(tmp_path)
    client = _app(store)
    operator, reviewer, admin = (_token(store, name) for name in ("operator", "reviewer", "admin"))
    path = "/api/management/v1/layer2/runs/r1/actions/retry"

    assert client.post(path, headers=_bearer(operator)).json() == {"actor": "operator"}
    locked = client.post(path, headers=_bearer(reviewer))
    assert locked.status_code == 403 and locked.json()["code"] == "FEATURE_LOCKED"

    state = client.get("/api/management/v1/access-control", headers=_bearer(admin)).json()
    features: dict[str, Any] = {item["role"]: item["features"] for item in state["roles"]}
    updated = client.put(
        "/api/management/v1/access-control/role-features",
        headers=_bearer(admin),
        json={
            "role_features": {
                "REVIEWER": [*features["REVIEWER"], "action.runControl"],
                "OPERATOR": [f for f in features["OPERATOR"] if f != "action.runControl"],
            },
            "expected_revision": state["revision"],
        },
    )
    assert updated.status_code == 200
    # The static OPERATOR-only check of the handler honours the administrator's grant.
    assert client.post(path, headers=_bearer(reviewer)).json() == {"actor": "reviewer"}
    assert client.post(path, headers=_bearer(operator)).json()["code"] == "FEATURE_LOCKED"
    stale = client.put(
        "/api/management/v1/access-control/role-features",
        headers=_bearer(admin),
        json={"role_features": {"REVIEWER": []}, "expected_revision": state["revision"]},
    )
    assert stale.status_code == 409


def test_only_the_administrator_manages_access(tmp_path: Path) -> None:
    store = _store(tmp_path)
    client = _app(store)
    operator, admin = _token(store, "operator"), _token(store, "admin")
    assert (
        client.get("/api/management/v1/access-control", headers=_bearer(operator)).status_code
        == 403
    )
    denied = client.post(
        "/api/management/v1/access-control/accounts/reviewer/password",
        headers=_bearer(operator),
        json={"password": "Another-pass-1"},
    )
    assert denied.status_code == 403
    short = client.post(
        "/api/management/v1/access-control/accounts/reviewer/password",
        headers=_bearer(admin),
        json={"password": "short"},
    )
    assert short.status_code == 422 and short.json()["code"] == "PASSWORD_TOO_SHORT"
    disabled = client.post(
        "/api/management/v1/access-control/accounts/reviewer",
        headers=_bearer(admin),
        json={"enabled": False},
    ).json()
    reviewer = next(item for item in disabled["accounts"] if item["username"] == "reviewer")
    assert reviewer["enabled"] is False
    signed_in = client.post(
        "/api/management/v1/auth/login",
        json={"username": "reviewer", "password": PASSWORDS["reviewer"]},
    )
    assert signed_in.status_code == 401


def test_sign_in_routes_are_absent_outside_accounts_mode(tmp_path: Path) -> None:
    app = FastAPI()
    app.state.container = SimpleNamespace(settings=_Settings("development_headers"))
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    assert client.get("/api/management/v1/auth/config").json()["sign_in_required"] is False
    response = client.post(
        "/api/management/v1/auth/login", json={"username": "admin", "password": "x"}
    )
    assert response.status_code == 404 and response.json()["code"] == "ACCOUNTS_DISABLED"


def test_missing_access_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(AccessControlError) as failure:
        AccessControlStore(tmp_path / "absent.json", SECRET)
    assert failure.value.code == "ACCOUNTS_NOT_PROVISIONED"
