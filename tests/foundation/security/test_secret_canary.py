"""Secret canary checks for the foundation developer environment."""

from __future__ import annotations

from pathlib import Path

import pytest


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
