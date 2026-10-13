"""Configuration failures are early, actionable, and secret-free."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError
from scripts.dev import validate_environment_file

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration


def _settings_values(tmp_path: Path) -> tuple[dict[str, object], str]:
    root = tmp_path / "runtime-secrets"
    root.mkdir()
    canary = "generated-runtime-value"
    operational = root / "operational"
    token = root / "token"
    operational.write_text(f"{canary}-operational", encoding="utf-8")
    token.write_text(f"{canary}-token", encoding="utf-8")
    return (
        {
            "profile": "test",
            "environment_id": "foundation-test-safe",
            "tenant_id": "tenant-safe",
            "compose_project": "data-platform-test-safe",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform_safe",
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
        },
        canary,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("api_port", 0),
        ("bind_host", "192.0.2.10"),
        ("publish_timeout_seconds", float("nan")),
        ("max_execution_attempts", 6),
        ("broker_url", "redis://user:password@redis:6379/0"),  # pragma: allowlist secret
    ],
)
def test_invalid_configuration_names_field_without_exposing_secret(
    tmp_path: Path, field: str, value: object
) -> None:
    values, canary = _settings_values(tmp_path)
    values[field] = value

    with pytest.raises(ValidationError) as captured:
        EnvironmentConfiguration(_env_file=None, **values)

    assert field in str(captured.value)
    assert canary not in str(captured.value)


@pytest.mark.unit
def test_missing_required_configuration_fails_before_runtime_construction(tmp_path: Path) -> None:
    values, canary = _settings_values(tmp_path)
    values.pop("environment_id")

    with pytest.raises(ValidationError) as captured:
        EnvironmentConfiguration(_env_file=None, **values)

    assert "environment_id" in str(captured.value)
    assert canary not in str(captured.value)


@pytest.mark.unit
def test_env_example_contains_only_valid_file_references() -> None:
    assert validate_environment_file(Path(".env.example")) == ()


@pytest.mark.unit
def test_inline_secret_assignment_is_reported_without_echoing_value(tmp_path: Path) -> None:
    template = tmp_path / "unsafe.env"
    inline_value = "generated-sensitive-value"
    template.write_text(f"DATA_PLATFORM_DEV_TOKEN={inline_value}\n", encoding="utf-8")

    violations = validate_environment_file(template)

    assert violations == ("1: inline secret is forbidden",)
    assert inline_value not in str(violations)


@pytest.mark.unit
def test_managed_broker_secret_must_be_file_backed_and_scoped(tmp_path: Path) -> None:
    values, canary = _settings_values(tmp_path)
    outside = tmp_path / "outside-broker-password"
    outside.write_text(f"{canary}-broker", encoding="utf-8")
    values.update(
        {
            "broker_host": "redis.example.com",
            "broker_port": 16379,
            "broker_database": 0,
            "broker_user": "default",
            "broker_password_file": outside,
            "broker_tls": True,
        }
    )

    with pytest.raises(ValidationError) as captured:
        EnvironmentConfiguration(_env_file=None, **values)

    assert "secret file must be located inside secret_root" in str(captured.value)
    assert canary not in str(captured.value)


@pytest.mark.unit
def test_compose_grants_only_foundation_secret_files() -> None:
    compose = Path("infra/compose.yml").read_text(encoding="utf-8")

    assert "crm-password" not in compose
    assert "minio-root" not in compose
    assert "operational-password" in compose
    assert "dev-token" in compose
    assert "DATA_PLATFORM_CRM" not in compose
