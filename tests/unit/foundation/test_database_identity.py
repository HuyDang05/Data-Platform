"""Canonical foundation database identity rules."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.foundation.infrastructure.configuration.settings import (
    DatabaseIdentity,
    EnvironmentConfiguration,
)


def _settings(tmp_path: Path) -> dict[str, object]:
    root = tmp_path / "runtime-secrets"
    root.mkdir()
    operational = root / "operational"
    token = root / "token"
    operational.write_text("operational-runtime", encoding="utf-8")
    token.write_text("local-runtime-token", encoding="utf-8")
    return {
        "profile": "test",
        "environment_id": "foundation-test-identity",
        "tenant_id": "tenant-identity",
        "compose_project": "data-platform-test-identity",
        "bind_host": "127.0.0.1",
        "api_port": 8000,
        "operational_identity": {
            "host": "operational-db",
            "port": 5432,
            "database": "platform_identity",
        },
        "operational_user": "platform_app",
        "secret_root": root,
        "operational_password_file": operational,
        "dev_token_file": token,
        "broker_url": "redis://redis:6379/0",
        "broker_host": None,
        "broker_port": None,
        "broker_database": None,
        "broker_user": None,
        "broker_password_file": None,
        "broker_tls": None,
    }


@pytest.mark.unit
def test_canonical_aliases_resolve_to_the_same_target() -> None:
    first = DatabaseIdentity(host=" Operational-DB. ", port=5432, database=" Platform_Main ")
    alias = DatabaseIdentity(host="operational-db", port=5432, database="platform_main")

    assert first.canonical == alias.canonical


@pytest.mark.unit
def test_database_identity_rejects_unsafe_names() -> None:
    with pytest.raises(ValidationError):
        DatabaseIdentity(host="operational db", port=5432, database="platform-main")


@pytest.mark.unit
def test_database_url_uses_only_the_one_operational_identity(tmp_path: Path) -> None:
    settings = EnvironmentConfiguration(_env_file=None, **_settings(tmp_path))
    url = settings.operational_database_url()

    assert url.host == "operational-db"
    assert url.database == "platform_identity"
    assert url.username == "platform_app"
    assert "operational-runtime" not in repr(settings)
