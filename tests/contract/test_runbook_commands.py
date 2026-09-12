"""Executable documentation contract for the local F000 runbooks."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.dev import (
    DOCUMENTED_COMMANDS,
    RunbookCommandError,
    extract_runbook_commands,
    validate_runbook_commands,
)


@pytest.mark.contract
def test_every_local_runbook_command_is_recognized_by_the_checked_in_cli() -> None:
    report = validate_runbook_commands(DOCUMENTED_COMMANDS)
    dev_commands = {
        command.argv[5]
        for command in report.commands
        if command.argv[:4] == ("uv", "run", "--frozen", "python")
        and len(command.argv) > 5
        and command.argv[4] == "scripts/dev.py"
    }

    assert report.ok
    assert report.command_count >= 20
    assert report.documents == tuple(
        path.relative_to(Path.cwd()).as_posix() for path in DOCUMENTED_COMMANDS
    )
    assert {
        "doctor",
        "bootstrap",
        "migrate",
        "health",
        "open-docs",
        "smoke",
        "quality",
        "verify",
        "logs",
        "restart",
        "stop",
        "evidence",
    }.issubset(dev_commands)


@pytest.mark.contract
def test_cli_help_lists_every_documented_lifecycle_subcommand() -> None:
    report = validate_runbook_commands(DOCUMENTED_COMMANDS)
    help_text = report.cli_help

    for command in (
        "doctor",
        "bootstrap",
        "migrate",
        "migration-status",
        "health",
        "open-docs",
        "smoke",
        "quality",
        "verify",
        "logs",
        "restart",
        "stop",
        "evidence",
    ):
        assert command in help_text


@pytest.mark.contract
def test_stale_or_fake_documented_commands_are_rejected(tmp_path: Path) -> None:
    stale = tmp_path / "stale.md"
    stale.write_text(
        """# Stale\n\n```bash\nuv run --frozen python scripts/dev.py imaginary-command\n```\n""",
        encoding="utf-8",
    )

    commands = extract_runbook_commands(stale)
    assert len(commands) == 1
    with pytest.raises(RunbookCommandError, match="imaginary-command"):
        validate_runbook_commands((stale,))
