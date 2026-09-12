"""Canonical operational/CRM database separation rules."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.foundation.infrastructure.configuration.settings import (
    DatabaseIdentity,
    EnvironmentConfiguration,
)


def _secret(path: Path, *parts: str) -> Path:
    path.write_text("".join(parts), encoding="utf-8")
    return path


def _settings(tmp_path: Path) -> dict[str, object]:
    root = tmp_path / "runtime-secrets"
    root.mkdir()
    return {
        "profile": "test",
        "environment_id": "f000-test-identity",
        "tenant_id": "tenant-identity",
        "compose_project": "data-platform-test-identity",
        "bind_host": "127.0.0.1",
        "api_port": 8000,
        "operational_identity": {
            "host": "operational-db",
            "port": 5432,
            "database": "platform_identity",
        },
        "crm_identity": {
            "host": "crm-db",
            "port": 5432,
            "database": "crm_identity",
        },
        "operational_user": "platform_app",
        "crm_user": "crm_app",
        "secret_root": root,
        "operational_password_file": _secret(root / "operational", "op-", "runtime"),
        "crm_password_file": _secret(root / "crm", "crm-", "runtime"),
        "dev_token_file": _secret(root / "token", "local-", "runtime-token"),
        "broker_url": "redis://redis:6379/0",
    }


@pytest.mark.unit
def test_canonical_aliases_resolve_to_the_same_target() -> None:
    first = DatabaseIdentity(host=" Operational-DB. ", port=5432, database=" Platform_Main ")
    alias = DatabaseIdentity(host="operational-db", port=5432, database="platform_main")

    assert first.canonical == alias.canonical


@pytest.mark.unit
def test_labels_and_credentials_do_not_make_one_target_distinct(tmp_path: Path) -> None:
    values = _settings(tmp_path)
    values["crm_identity"] = {
        "host": "OPERATIONAL-DB.",
        "port": 5432,
        "database": "PLATFORM_IDENTITY",
    }
    values["crm_user"] = "a_different_label"

    with pytest.raises(ValidationError, match="canonical target"):
        EnvironmentConfiguration.model_validate(values)


@pytest.mark.unit
def test_same_database_name_on_distinct_hosts_is_allowed(tmp_path: Path) -> None:
    values = _settings(tmp_path)
    values["crm_identity"] = {
        "host": "crm-db",
        "port": 5432,
        "database": "platform_identity",
    }

    settings = EnvironmentConfiguration.model_validate(values)

    assert settings.operational_identity.canonical != settings.crm_identity.canonical


@pytest.mark.unit
def test_side_effect_boundary_rechecks_a_constructed_collision(tmp_path: Path) -> None:
    settings = EnvironmentConfiguration.model_validate(_settings(tmp_path))
    bypassed = settings.model_copy(update={"crm_identity": settings.operational_identity})

    with pytest.raises(ValueError, match="canonical target"):
        bypassed.operational_database_url()
