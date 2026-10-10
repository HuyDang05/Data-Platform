"""Executable documentation contract for the reset developer CLI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

DOCUMENTS = (Path("README.md"), Path("docs/runbooks/local-development.md"))
COMMANDS = ("doctor", "quality", "verify", "migration-check", "up", "down")


@pytest.mark.contract
def test_cli_help_lists_the_small_supported_surface() -> None:
    completed = subprocess.run(  # noqa: S603
        [sys.executable, "scripts/dev.py", "--help"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    for command in COMMANDS:
        assert command in completed.stdout


@pytest.mark.contract
def test_documentation_uses_only_supported_lifecycle_commands() -> None:
    combined = "\n".join(path.read_text(encoding="utf-8") for path in DOCUMENTS)

    for command in COMMANDS:
        assert f"scripts/dev.py {command}" in combined
    assert "scripts/dev.py bootstrap" not in combined
    assert "scripts/dev.py source-" not in combined
