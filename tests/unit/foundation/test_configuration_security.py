"""AC-008 configuration failures are early, actionable, and secret-free."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from scripts.dev import validate_environment_file

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration


def _settings_values(tmp_path: Path) -> tuple[dict[str, object], str]:
    root = tmp_path / "runtime-secrets"
    root.mkdir()
    canary = "generated-runtime-value"
    paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        paths[name] = root / name
        paths[name].write_text(f"{canary}-{name}", encoding="utf-8")
    return (
        {
            "profile": "test",
            "environment_id": "f000-test-safe",
            "tenant_id": "tenant-safe",
            "compose_project": "data-platform-test-safe",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform_safe",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm_safe"},
            "operational_user": "platform_app",
            "crm_user": "crm_app",
            "secret_root": root,
            "operational_password_file": paths["operational"],
            "crm_password_file": paths["crm"],
            "dev_token_file": paths["token"],
            "broker_url": "redis://redis:6379/0",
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
        ("broker_url", "redis://user:" + "password" + "@redis:6379/0"),
    ],
)
def test_invalid_configuration_names_field_without_exposing_secret(
    tmp_path: Path, field: str, value: object
) -> None:
    values, canary = _settings_values(tmp_path)
    values[field] = value

    with pytest.raises(ValidationError) as captured:
        EnvironmentConfiguration.model_validate(values)

    rendered = str(captured.value)
    assert field in rendered
    assert canary not in rendered


@pytest.mark.unit
def test_missing_required_configuration_fails_before_runtime_construction(tmp_path: Path) -> None:
    values, canary = _settings_values(tmp_path)
    values.pop("environment_id")

    with pytest.raises(ValidationError) as captured:
        EnvironmentConfiguration.model_validate(values)

    assert "environment_id" in str(captured.value)
    assert canary not in str(captured.value)


@pytest.mark.unit
def test_env_example_contains_only_file_references_for_secrets() -> None:
    values = validate_environment_file(Path(".env.example"))

    sensitive = [key for key in values if any(word in key for word in ("PASSWORD", "TOKEN"))]
    assert sensitive
    assert all(key.endswith("_FILE") for key in sensitive)
    assert all(values[key].startswith(".secrets/") for key in sensitive)


@pytest.mark.unit
def test_inline_secret_assignment_is_rejected_without_echoing_its_value(tmp_path: Path) -> None:
    template = tmp_path / "unsafe.env"
    inline_value = "".join(("generated-", "sensitive-", "value"))
    template.write_text(f"DATA_PLATFORM_DEV_TOKEN={inline_value}\n", encoding="utf-8")

    with pytest.raises(ValueError) as captured:
        validate_environment_file(template)

    assert "inline secret is forbidden" in str(captured.value)
    assert inline_value not in str(captured.value)


@pytest.mark.unit
def test_optional_crm_credential_is_not_required_by_application_process(tmp_path: Path) -> None:
    values, _ = _settings_values(tmp_path)
    values.pop("crm_password_file")

    settings = EnvironmentConfiguration.model_validate(values)

    with pytest.raises(ValueError, match="not granted"):
        settings.crm_password()


@pytest.mark.unit
def test_compose_grants_each_service_only_its_required_secret_files() -> None:
    compose = yaml.safe_load(Path("infra/compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert services["operational-db"]["secrets"] == ["operational-password"]
    assert services["crm-db"]["secrets"] == ["crm-password"]
    assert services["api"]["secrets"] == ["operational-password", "dev-token"]
    assert services["worker"]["secrets"] == [
        "operational-password",
        "crm-password",
        "dev-token",
    ]
    assert "DATA_PLATFORM_CRM_PASSWORD_FILE" not in services["api"]["environment"]
    assert (
        services["worker"]["environment"]["DATA_PLATFORM_CRM_PASSWORD_FILE"]
        == "/run/secrets/crm-password"  # noqa: S105 - secret file path, not secret value
    )
    for service in services.values():
        for key in service.get("environment", {}):
            if "PASSWORD" in key or "TOKEN" in key:
                assert key.endswith("_FILE")
