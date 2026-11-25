"""Small, safe developer CLI for the foundation-only baseline."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from data_platform import __version__

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = PROJECT_ROOT / "infra" / "compose.yml"
EXPECTED_PYTHON = "3.12.11"
EXPECTED_UV = "0.12.7"
FOUNDATION_MIGRATION_HEAD = "f000_0001"
LAYER1_MIGRATION_HEAD = "l1m03_0002"
LAYER2_MIGRATION_HEAD = "l2w5_0001"
LAYER3_CURATED_MIGRATION_HEAD = "l3m01_0004"
_PROJECT_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{2,62}$")
_ENVIRONMENT_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_SECRET_KEY = re.compile(r"(?:PASSWORD|SECRET|TOKEN|API_KEY)(?:_FILE)?$")


@dataclass(frozen=True, slots=True)
class Check:
    """One developer precondition result."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    """Isolated identity for one Compose project."""

    profile: str
    run_id: str
    project_root: Path = PROJECT_ROOT
    api_port: int = 8000

    @classmethod
    def for_profile(
        cls,
        profile: str,
        *,
        run_id: str | None = None,
        api_port: int = 8000,
        project_root: Path = PROJECT_ROOT,
    ) -> ProfileConfig:
        if profile not in {"development", "test", "ci"}:
            raise ValueError("profile must be development, test, or ci")
        raw = run_id or ("development" if profile == "development" else "")
        suffix = re.sub(r"[^a-z0-9]", "", raw.lower())[:12]
        if len(suffix) < 3:
            raise ValueError("run_id must contain at least three alphanumeric characters")
        return cls(
            profile=profile,
            run_id=suffix,
            project_root=project_root.resolve(),
            api_port=api_port,
        )

    @property
    def compose_project(self) -> str:
        return f"data-platform-{self.profile}-{self.run_id}"

    @property
    def environment_id(self) -> str:
        return f"foundation-{self.profile}-{self.run_id}"

    @property
    def tenant_id(self) -> str:
        return f"tenant-{self.run_id}"

    @property
    def operational_database(self) -> str:
        return f"platform_{self.run_id}"

    @property
    def secret_root(self) -> Path:
        return self.project_root / ".secrets" / self.compose_project

    @property
    def image_name(self) -> str:
        return f"kltn-data-platform:{self.compose_project}"

    def compose_environment(self) -> dict[str, str]:
        revision_root = self.project_root if (self.project_root / ".git").exists() else PROJECT_ROOT
        revision = _capture(("git", "rev-parse", "HEAD"), cwd=revision_root).strip()
        return {
            "DATA_PLATFORM_PROFILE": self.profile,
            "DATA_PLATFORM_ENVIRONMENT_ID": self.environment_id,
            "DATA_PLATFORM_TENANT_ID": self.tenant_id,
            "DATA_PLATFORM_COMPOSE_PROJECT": self.compose_project,
            "DATA_PLATFORM_OPERATIONAL_HOST": "operational-db",
            "DATA_PLATFORM_OPERATIONAL_PORT": "5432",
            "DATA_PLATFORM_OPERATIONAL_DATABASE": self.operational_database,
            "DATA_PLATFORM_OPERATIONAL_USER": "platform_app",
            "DATA_PLATFORM_HOST_API_PORT": str(self.api_port),
            "DATA_PLATFORM_HOST_SECRET_ROOT": str(self.secret_root),
            "DATA_PLATFORM_IMAGE_NAME": self.image_name,
            "DATA_PLATFORM_APP_VERSION": __version__,
            "DATA_PLATFORM_SOURCE_REVISION": revision,
            "DATA_PLATFORM_BUILT_AT": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS": ",".join(
                (
                    FOUNDATION_MIGRATION_HEAD,
                    LAYER1_MIGRATION_HEAD,
                    LAYER2_MIGRATION_HEAD,
                    LAYER3_CURATED_MIGRATION_HEAD,
                )
            ),
        }


def _capture(command: Sequence[str], *, cwd: Path = PROJECT_ROOT) -> str:
    completed = subprocess.run(  # noqa: S603 - argv is explicit and shell=False
        list(command),
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return completed.stdout


def run_command(
    command: Sequence[str],
    *,
    cwd: Path = PROJECT_ROOT,
    env: Mapping[str, str] | None = None,
) -> None:
    """Run one explicit command without invoking a shell."""
    subprocess.run(  # noqa: S603 - callers provide fixed argv tokens
        list(command),
        cwd=cwd,
        env=dict(env) if env is not None else None,
        check=True,
        timeout=900,
    )


def compose_command(config: ProfileConfig, *arguments: str) -> tuple[str, ...]:
    """Build a Compose command scoped to one validated project name."""
    if not _PROJECT_NAME.fullmatch(config.compose_project):
        raise ValueError("unsafe Compose project name")
    return (
        "docker",
        "compose",
        "--file",
        str(COMPOSE_FILE),
        "--project-name",
        config.compose_project,
        *arguments,
    )


def compose_environment(config: ProfileConfig) -> dict[str, str]:
    """Merge non-secret Compose settings into a copy of the process environment."""
    environment = {**os.environ, **config.compose_environment()}
    environment.setdefault(
        "DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME",
        "true" if config.profile in {"development", "test"} else "false",
    )
    return environment


def validate_environment_file(path: Path) -> tuple[str, ...]:
    """Return unsafe assignments found in an environment file."""
    violations: list[str] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            violations.append(f"{number}: malformed assignment")
            continue
        key, value = line.split("=", 1)
        if not _ENVIRONMENT_KEY.fullmatch(key):
            violations.append(f"{number}: invalid key")
        if _SECRET_KEY.search(key) and not key.endswith("_FILE") and value:
            violations.append(f"{number}: inline secret is forbidden")
    return tuple(violations)


def collect_doctor_report() -> tuple[Check, ...]:
    """Inspect toolchain and daemon readiness without changing state."""
    checks: list[Check] = [
        Check(
            "python",
            sys.version.split()[0] == EXPECTED_PYTHON,
            f"expected {EXPECTED_PYTHON}, got {sys.version.split()[0]}",
        )
    ]
    for name, command, expected in (
        ("uv", ("uv", "--version"), EXPECTED_UV),
        ("docker-compose", ("docker", "compose", "version", "--short"), None),
    ):
        try:
            output = _capture(command).strip()
        except (OSError, subprocess.SubprocessError) as error:
            checks.append(Check(name, False, type(error).__name__))
        else:
            detected_tokens = output.split()
            checks.append(
                Check(
                    name,
                    expected is None or expected in detected_tokens,
                    f"detected {output}",
                )
            )
    try:
        _capture(("docker", "info", "--format", "{{.ServerVersion}}"))
    except (OSError, subprocess.SubprocessError) as error:
        checks.append(Check("docker-daemon", False, type(error).__name__))
    else:
        checks.append(Check("docker-daemon", True, "ready"))
    return tuple(checks)


def _prepare_secrets(config: ProfileConfig) -> None:
    allowed_root = (config.project_root / ".secrets").resolve()
    target = config.secret_root.resolve()
    if not target.is_relative_to(allowed_root):
        raise ValueError("secret root escaped the workspace secret directory")
    target.mkdir(parents=True, exist_ok=True)
    for name in ("operational-password", "dev-token"):
        path = target / name
        if not path.exists():
            path.write_text(secrets.token_urlsafe(32), encoding="utf-8")


def migration_check() -> dict[str, object]:
    """Verify every executable migration namespace and exact supported head."""
    foundation = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "migrations" / "alembic.ini"))
    ).get_heads()
    layer1 = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "migrations" / "alembic-layer1.ini"))
    ).get_heads()
    layer2 = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "migrations" / "alembic-layer2.ini"))
    ).get_heads()
    layer3_curated = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "migrations" / "alembic-layer3-curated.ini"))
    ).get_heads()
    ok = (
        foundation == [FOUNDATION_MIGRATION_HEAD]
        and layer1 == [LAYER1_MIGRATION_HEAD]
        and layer2 == [LAYER2_MIGRATION_HEAD]
        and layer3_curated == [LAYER3_CURATED_MIGRATION_HEAD]
    )
    return {
        "ok": ok,
        "foundation_heads": foundation,
        "layer1_heads": layer1,
        "layer2_heads": layer2,
        "layer3_curated_heads": layer3_curated,
    }


def quality() -> None:
    """Run the deterministic local reset gates."""
    commands = (
        ("uv", "sync", "--frozen", "--check"),
        ("uv", "run", "ruff", "format", "--check", "."),
        ("uv", "run", "ruff", "check", "."),
        ("uv", "run", "mypy"),
        ("uv", "run", "python", "scripts/check_architecture.py"),
        ("uv", "run", "python", "scripts/verify_contracts.py"),
        ("uv", "run", "pytest"),
    )
    for command in commands:
        run_command(command)


def up(config: ProfileConfig) -> None:
    """Build and start only this foundation project; never remove volumes."""
    _prepare_secrets(config)
    environment = compose_environment(config)
    run_command(compose_command(config, "config", "--quiet"), env=environment)
    run_command(
        compose_command(config, "up", "--detach", "operational-db", "redis"),
        env=environment,
    )
    run_command(compose_command(config, "build", "api", "worker"), env=environment)
    run_command(compose_command(config, "run", "--rm", "api", "migrate"), env=environment)
    run_command(compose_command(config, "up", "--detach", "api", "worker"), env=environment)


def down(config: ProfileConfig) -> None:
    """Stop this exact Compose project without deleting its volumes."""
    run_command(
        compose_command(config, "down", "--remove-orphans"),
        env=compose_environment(config),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("doctor", "quality", "verify", "migration-check", "up", "down")
    )
    parser.add_argument("--profile", choices=("development", "test", "ci"), default="development")
    parser.add_argument("--run-id")
    parser.add_argument("--api-port", type=int, default=8000)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.command == "doctor":
        checks = collect_doctor_report()
        ok = all(check.passed for check in checks)
        print(json.dumps({"ok": ok, "checks": [asdict(check) for check in checks]}))
        return 0 if ok else 2
    if arguments.command == "migration-check":
        result = migration_check()
        print(json.dumps(result, sort_keys=True))
        return 0 if result["ok"] else 1
    if arguments.command == "quality":
        quality()
        print(json.dumps({"ok": True, "command": arguments.command}))
        return 0
    if arguments.command == "verify":
        quality()
        print(json.dumps({"ok": True, "command": arguments.command}))
        return 0
    config = ProfileConfig.for_profile(
        arguments.profile,
        run_id=arguments.run_id,
        api_port=arguments.api_port,
    )
    if arguments.command == "up":
        checks = collect_doctor_report()
        if not all(check.passed for check in checks):
            print(json.dumps({"ok": False, "checks": [asdict(check) for check in checks]}))
            return 2
        up(config)
    else:
        down(config)
    print(json.dumps({"ok": True, "command": arguments.command, "project": config.compose_project}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
