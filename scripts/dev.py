"""Safe local command primitives used by the F000 developer workflow."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from data_platform.shared.kernel.errors import PlatformError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = PROJECT_ROOT / "infra" / "compose.yml"
_ALLOWED_EXECUTABLES = frozenset({"docker", "git", "uv"})
_COMPOSE_PROJECT_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}$")


class CommandFailed(PlatformError):
    """A child process returned a controlled non-zero exit status."""


class CommandTimedOut(PlatformError):
    """A child process exceeded its explicit budget."""


def validate_compose_project(project: str) -> str:
    """Reject ambiguous or wildcard-like Docker Compose project names."""
    normalized = project.strip().lower()
    if not _COMPOSE_PROJECT_PATTERN.fullmatch(normalized):
        raise ValueError("compose project must be an exact 3-63 character lowercase identifier")
    return normalized


def compose_command(project: str, *arguments: str) -> list[str]:
    """Build an argument array scoped to exactly one Compose project."""
    return [
        "docker",
        "compose",
        "--project-name",
        validate_compose_project(project),
        "--file",
        str(COMPOSE_FILE),
        *arguments,
    ]


def run_command(
    arguments: Sequence[str],
    *,
    timeout_seconds: float,
    cwd: Path = PROJECT_ROOT,
    environment: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run an allowlisted argument array without a shell and within the repository."""
    if not arguments:
        raise ValueError("command arguments must not be empty")
    executable = Path(arguments[0]).stem.lower()
    if executable not in _ALLOWED_EXECUTABLES:
        raise ValueError(f"executable is not allowlisted: {executable}")
    if timeout_seconds <= 0:
        raise ValueError("command timeout must be greater than zero")
    resolved_cwd = cwd.resolve()
    if not resolved_cwd.is_relative_to(PROJECT_ROOT):
        raise ValueError("command working directory must remain inside the project")
    child_environment = os.environ.copy()
    if environment:
        child_environment.update(environment)
    try:
        result = subprocess.run(  # noqa: S603 - executable allowlist and shell=False are enforced
            list(arguments),
            cwd=resolved_cwd,
            env=child_environment,
            check=False,
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise CommandTimedOut(
            code="COMMAND_TIMEOUT",
            message="Command exceeded its configured time budget",
            retryable=True,
            details={"executable": executable},
        ) from exc
    if result.returncode != 0:
        raise CommandFailed(
            code="COMMAND_FAILED",
            message="Command failed with a non-zero exit status",
            retryable=False,
            details={"executable": executable, "exit_code": result.returncode},
        )
    return result
