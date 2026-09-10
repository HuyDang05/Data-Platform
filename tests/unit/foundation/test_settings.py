"""Strict configuration and database identity tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.foundation.infrastructure.configuration.settings import (
    DatabaseIdentity,
    EnvironmentConfiguration,
)


def _write_secret(path: Path, value: str) -> Path:
    path.write_text(value, encoding="utf-8")
    return path


def _valid_settings(tmp_path: Path) -> dict[str, object]:
    secret_root = tmp_path / "secrets" / "f000-dev"
    secret_root.mkdir(parents=True)
    return {
        "profile": "development",
        "environment_id": "f000-dev",
        "tenant_id": "synthetic-tenant",
        "compose_project": "kltn-data-platform-dev",
        "bind_host": "127.0.0.1",
        "api_port": 8000,
        "operational_identity": {
            "host": "Operational-DB.",
            "port": 5432,
            "database": "PLATFORM",
        },
        "crm_identity": {"host": "crm-db", "port": 5432, "database": "CRM_DEMO"},
        "operational_user": "platform_app",
        "crm_user": "crm_app",
        "operational_password_file": _write_secret(secret_root / "operational", "op-pass\n"),
        "crm_password_file": _write_secret(secret_root / "crm", "crm-pass\n"),
        "dev_token_file": _write_secret(secret_root / "token", "dev-token\n"),
        "secret_root": secret_root,
        "broker_url": "redis://redis:6379/0",
    }


@pytest.mark.unit
def test_required_configuration_has_no_unsafe_fallback() -> None:
    with pytest.raises(ValidationError):
        EnvironmentConfiguration(_env_file=None)


@pytest.mark.unit
def test_database_identity_is_canonical_and_credential_free() -> None:
    identity = DatabaseIdentity(host=" Operational-DB. ", port=5432, database=" PLATFORM ")

    assert identity.canonical == ("operational-db", 5432, "platform")
    assert "password" not in repr(identity).lower()


@pytest.mark.unit
def test_settings_load_secrets_only_from_scoped_files(tmp_path: Path) -> None:
    settings = EnvironmentConfiguration.model_validate(_valid_settings(tmp_path))

    assert settings.operational_password().get_secret_value() == "op-pass"
    assert settings.crm_password().get_secret_value() == "crm-pass"
    assert settings.development_token().get_secret_value() == "dev-token"
    assert "op-pass" not in repr(settings)


@pytest.mark.unit
def test_database_identities_must_be_distinct(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    values["crm_identity"] = {
        "host": "operational-db",
        "port": 5432,
        "database": "platform",
    }

    with pytest.raises(ValidationError, match="must be different"):
        EnvironmentConfiguration.model_validate(values)


@pytest.mark.unit
def test_empty_secret_is_rejected_during_configuration_validation(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    token_file = values["dev_token_file"]
    assert isinstance(token_file, Path)
    token_file.write_text("\n", encoding="utf-8")

    with pytest.raises(ValidationError, match="must not be empty"):
        EnvironmentConfiguration.model_validate(values)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"health_check_timeout_seconds": float("inf")}, "finite and greater than zero"),
        (
            {"health_check_timeout_seconds": 6, "health_overall_timeout_seconds": 5},
            "health check timeout",
        ),
        ({"worker_soft_limit_seconds": 10, "worker_hard_limit_seconds": 10}, "soft"),
        ({"result_retention_hours": 23}, "at least 24"),
    ],
)
def test_budget_relationships_are_finite_and_bounded(
    tmp_path: Path, overrides: dict[str, object], message: str
) -> None:
    values = _valid_settings(tmp_path)
    values.update(overrides)

    with pytest.raises(ValidationError, match=message):
        EnvironmentConfiguration.model_validate(values)
