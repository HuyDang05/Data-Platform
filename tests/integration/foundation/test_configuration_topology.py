"""Integration checks for migration and Compose configuration topology."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from scripts.dev import ProfileConfig, compose_command


@pytest.mark.integration
def test_only_foundation_migration_is_executable() -> None:
    foundation = ScriptDirectory.from_config(Config("alembic.ini"))
    layer1 = ScriptDirectory.from_config(Config("alembic-layer1.ini"))

    assert foundation.get_heads() == ["f000_0001"]
    assert layer1.get_heads() == ["l1m01_0001"]


@pytest.mark.integration
def test_compose_exposes_only_foundation_services(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id="resetcheck01",
        project_root=tmp_path,
    )
    environment = {**os.environ, **config.compose_environment()}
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
