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
    secret_root = tmp_path / "secrets" / "foundation-dev"
    secret_root.mkdir(parents=True)
    return {
        "profile": "development",
        "environment_id": "foundation-dev",
        "tenant_id": "synthetic-tenant",
        "compose_project": "kltn-data-platform-dev",
        "bind_host": "127.0.0.1",
        "api_port": 8000,
        "operational_identity": {
            "host": "Operational-DB.",
            "port": 5432,
            "database": "PLATFORM",
        },
        "operational_user": "platform_app",
        "operational_password_file": _write_secret(secret_root / "operational", "op-pass\n"),
        "dev_token_file": _write_secret(secret_root / "token", "dev-token\n"),
        "secret_root": secret_root,
        "broker_url": "redis://redis:6379/0",
        "broker_host": None,
        "broker_port": None,
        "broker_database": None,
        "broker_user": None,
        "broker_password_file": None,
        "broker_tls": None,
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
    settings = EnvironmentConfiguration(_env_file=None, **_valid_settings(tmp_path))

    assert settings.operational_password().get_secret_value() == "op-pass"
    assert settings.development_token().get_secret_value() == "dev-token"
    assert "op-pass" not in repr(settings)


@pytest.mark.unit
def test_credential_store_is_separate_from_read_only_secret_inputs(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    credential_store = tmp_path / "durable-credentials"
    values["credential_store_root"] = credential_store

    settings = EnvironmentConfiguration(_env_file=None, **values)

    assert settings.credential_store_root == credential_store
    assert settings.credential_store_root != settings.secret_root


@pytest.mark.unit
def test_managed_broker_configuration_uses_file_backed_credentials(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    secret_root = values["secret_root"]
    assert isinstance(secret_root, Path)
    broker_password = _write_secret(secret_root / "broker", "broker value:@/%\n")
    values.update(
        {
            "broker_host": " Redis.Example.COM. ",
            "broker_port": 16379,
            "broker_database": 0,
            "broker_user": "default",
            "broker_password_file": broker_password,
            "broker_tls": True,
        }
    )

    settings = EnvironmentConfiguration(_env_file=None, **values)

    expected_broker_url = "rediss://default:broker%20value%3A%40%2F%25@redis.example.com:16379/0"
    assert settings.broker_connection_url().get_secret_value() == expected_broker_url
    assert "broker value" not in repr(settings)
    assert "broker value" not in str(settings.broker_connection_url())


@pytest.mark.unit
def test_legacy_local_broker_url_remains_supported(tmp_path: Path) -> None:
    settings = EnvironmentConfiguration(_env_file=None, **_valid_settings(tmp_path))

    assert settings.broker_connection_url().get_secret_value() == "redis://redis:6379/0"


@pytest.mark.unit
def test_partial_managed_broker_configuration_is_rejected(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    values["broker_host"] = "redis.example.com"

    with pytest.raises(ValidationError, match="managed broker configuration"):
        EnvironmentConfiguration(_env_file=None, **values)


@pytest.mark.unit
def test_unknown_legacy_database_fields_are_rejected(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    values["crm_identity"] = {"host": "other-db", "port": 5432, "database": "other"}

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        EnvironmentConfiguration(_env_file=None, **values)


@pytest.mark.unit
def test_empty_secret_is_rejected_during_configuration_validation(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    token_file = values["dev_token_file"]
    assert isinstance(token_file, Path)
    token_file.write_text("\n", encoding="utf-8")

    with pytest.raises(ValidationError, match="must not be empty"):
        EnvironmentConfiguration(_env_file=None, **values)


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
        EnvironmentConfiguration(_env_file=None, **values)


@pytest.mark.unit
def test_google_drive_runtime_is_fail_closed_outside_development_or_test(tmp_path: Path) -> None:
    values = _valid_settings(tmp_path)
    development = EnvironmentConfiguration(_env_file=None, **values)
    assert development.enable_google_drive_runtime is None
    assert development.google_drive_runtime_enabled is True

    values.update({"enable_google_drive_runtime": False})
    assert EnvironmentConfiguration(_env_file=None, **values).google_drive_runtime_enabled is False

    values.update({"profile": "ci", "enable_google_drive_runtime": None})
    assert EnvironmentConfiguration(_env_file=None, **values).google_drive_runtime_enabled is False

    values.update({"profile": "ci", "enable_google_drive_runtime": True})
    with pytest.raises(ValidationError, match="Google Drive runtime"):
        EnvironmentConfiguration(_env_file=None, **values)
