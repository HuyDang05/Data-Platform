"""Secret canary checks for the foundation developer environment."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from scripts.dev import ProfileConfig, _prepare_secrets


@pytest.mark.security
def test_generated_secret_values_never_enter_compose_environment(tmp_path: Path) -> None:
    canary = "runtime-canary-architecture-reset"
    config = ProfileConfig.for_profile(
        "test",
        run_id="canarycheck",
        project_root=tmp_path,
    )

    with (
        patch("scripts.dev.secrets.token_urlsafe", return_value=canary),
        patch("scripts.dev._capture", return_value="a" * 40),
    ):
        _prepare_secrets(config)
        environment = config.compose_environment()

    assert (config.secret_root / "operational-password").read_text(encoding="utf-8") == canary
    assert (config.secret_root / "dev-token").read_text(encoding="utf-8") == canary
    assert canary not in json.dumps(environment, sort_keys=True)
    assert all("PASSWORD" not in key and "TOKEN" not in key for key in environment)


@pytest.mark.security
def test_example_environment_contains_only_secret_file_references() -> None:
    assignments = {
        key: value
        for line in Path(".env.example").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
        for key, value in (line.split("=", 1),)
    }

    sensitive = {
        key: value for key, value in assignments.items() if "PASSWORD" in key or "TOKEN" in key
    }
    assert sensitive
    assert all(key.endswith("_FILE") for key in sensitive)
