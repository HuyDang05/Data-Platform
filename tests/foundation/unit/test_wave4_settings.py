from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration


def _secret(path: Path, value: str) -> Path:
    path.write_text(value, encoding="utf-8")
    return path


def _settings(tmp_path: Path) -> dict[str, object]:
    root = tmp_path / "secrets"
    root.mkdir()
    return {
        "profile": "production_like",
        "environment_id": "production-like",
        "tenant_id": "synthetic-tenant",
        "compose_project": "data-platform-production-like",
        "bind_host": "127.0.0.1",
        "api_port": 8000,
        "operational_identity": {"host": "postgres", "port": 5432, "database": "platform"},
        "operational_user": "platform_app",
        "secret_root": root,
        "operational_password_file": _secret(root / "db", "db-secret"),
        "dev_token_file": _secret(root / "token", "not-used-in-production"),
        "broker_url": "rediss://redis:6379/0",
        "enable_layer2_runtime": True,
    }


def test_production_like_profile_fails_fast_without_required_dependencies(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="production-like Layer 2 is missing"):
        EnvironmentConfiguration(_env_file=None, **_settings(tmp_path))


def test_production_like_profile_accepts_only_file_backed_keys_and_all_gates(
    tmp_path: Path,
) -> None:
    values = _settings(tmp_path)
    root = values["secret_root"]
    assert isinstance(root, Path)
    values.update(
        {
            "layer2_artifact_store_endpoint": "http://minio:9000",
            "layer2_artifact_store_bucket": "data-platform-artifacts",
            "layer2_artifact_store_region": "us-east-1",
            "layer2_artifact_store_access_key_id": "platform",
            "layer2_artifact_store_secret_key_file": _secret(root / "s3", "s3-secret"),
            "layer2_encryption_master_key_file": _secret(root / "kek", "a" * 44),
            "layer2_encryption_key_version": "kek-v1",
            "enable_layer2_durable_outbox": True,
            "enable_layer2_production_index": True,
            "enable_layer2_recovery_worker": True,
            "enable_layer2_observability": True,
        }
    )
    settings = EnvironmentConfiguration(_env_file=None, **values)

    assert settings.layer2_content_root is None
    assert settings.layer2_artifact_secret_key().get_secret_value() == "s3-secret"
