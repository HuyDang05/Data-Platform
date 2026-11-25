"""AC-026 local bearer identity and non-disclosing scope tests."""

from __future__ import annotations

import hmac
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.security import HTTPAuthorizationCredentials

from data_platform.foundation.api.security import LOCAL_ACTOR_ID, LocalAccessPolicy
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.shared.kernel.errors import PlatformError


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    root = tmp_path / "secrets"
    root.mkdir()
    files = {}
    for name in ("operational", "token"):
        files[name] = root / name
        files[name].write_text(f"runtime-{name}-value", encoding="utf-8")
    return EnvironmentConfiguration(
        _env_file=None,
        **{
            "profile": "development",
            "environment_id": "foundation-development",
            "tenant_id": "tenant-development",
            "compose_project": "data-platform-development-dev",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform_dev",
            },
            "operational_user": "platform_app",
            "secret_root": root,
            "operational_password_file": files["operational"],
            "dev_token_file": files["token"],
            "broker_url": "redis://redis:6379/0",
            "broker_host": None,
            "broker_port": None,
            "broker_database": None,
            "broker_user": None,
            "broker_password_file": None,
            "broker_tls": None,
        },
    )


def _bearer(value: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=value)


@pytest.mark.security
def test_opaque_token_maps_to_server_owned_actor_with_constant_time_comparison(
    tmp_path: Path,
) -> None:
    policy = LocalAccessPolicy(_settings(tmp_path))

    with patch(
        "data_platform.foundation.api.security.hmac.compare_digest", wraps=hmac.compare_digest
    ) as compared:
        actor = policy.authorize(
            _bearer("runtime-token-value"),
            environment_id="foundation-development",
            tenant_id="tenant-development",
            conceal_scope=False,
        )

    assert actor == LOCAL_ACTOR_ID
    assert compared.call_count == 1


@pytest.mark.security
@pytest.mark.parametrize("credentials", [None, _bearer("wrong-runtime-value")])
def test_missing_or_wrong_token_returns_one_non_disclosing_error(
    tmp_path: Path, credentials: HTTPAuthorizationCredentials | None
) -> None:
    policy = LocalAccessPolicy(_settings(tmp_path))

    with pytest.raises(PlatformError) as captured:
        policy.authorize(
            credentials,
            environment_id="foundation-development",
            tenant_id="tenant-development",
            conceal_scope=False,
        )

    assert captured.value.code == "AUTHENTICATION_REQUIRED"
    assert "wrong-runtime-value" not in captured.value.message


@pytest.mark.security
def test_wrong_context_is_forbidden_for_mutation_and_concealed_for_read(tmp_path: Path) -> None:
    policy = LocalAccessPolicy(_settings(tmp_path))
    credential = _bearer("runtime-token-value")

    with pytest.raises(PlatformError) as mutation:
        policy.authorize(
            credential,
            environment_id="foundation-development",
            tenant_id="tenant-other",
            conceal_scope=False,
        )
    with pytest.raises(PlatformError) as read:
        policy.authorize(
            credential,
            environment_id="foundation-development",
            tenant_id="tenant-other",
            conceal_scope=True,
        )

    assert mutation.value.code == "ACCESS_DENIED"
    assert read.value.code == "NOT_FOUND"
    assert "tenant-other" not in mutation.value.message + read.value.message
