"""Integration checks for migration and Compose configuration topology."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from scripts.dev import ProfileConfig, compose_command, compose_environment


@pytest.mark.integration
def test_only_foundation_migration_is_executable() -> None:
    foundation = ScriptDirectory.from_config(Config("migrations/alembic.ini"))
    layer1 = ScriptDirectory.from_config(Config("migrations/alembic-layer1.ini"))

    assert foundation.get_heads() == ["f000_0001"]
    assert layer1.get_heads() == ["l1m03_0002"]


@pytest.mark.integration
def test_compose_exposes_only_foundation_services(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id="resetcheck01",
        project_root=tmp_path,
    )
    environment = compose_environment(config)
    assert environment["DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS"] == (
        "f000_0001,l1m03_0002,l2w5_0001,l3m01_0004"
    )
    assert environment["DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME"] == "true"
    completed = subprocess.run(  # noqa: S603
        [*compose_command(config, "config", "--services")],
        cwd=Path.cwd(),
        env=environment,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert set(completed.stdout.splitlines()) == {"operational-db", "redis", "api", "worker"}

    compose = Path("infra/compose.yml").read_text(encoding="utf-8")
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    assert "DATA_PLATFORM_CREDENTIAL_STORE_ROOT: /var/lib/data-platform/credentials" in compose
    assert "credential-data:/var/lib/data-platform/credentials" in compose
    assert "credential-data:" in compose
    assert (
        'DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS: "${DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS}"'
        in compose
    )
    assert (
        "DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME: "
        '"${DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME:-false}"' in compose
    )
    assert "SUPPORTED_MIGRATION_HEADS=f000_0001,l1m03_0002,l2w5_0001" in dockerfile
    assert "chown -R app:app /var/lib/data-platform" in dockerfile
