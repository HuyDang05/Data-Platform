"""Small, safe developer CLI: environment doctor, migration check and quality gate."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_PYTHON = "3.12.11"
EXPECTED_UV = "0.12.7"
FOUNDATION_MIGRATION_HEAD = "f000_0001"
LAYER1_MIGRATION_HEAD = "l1m03_0002"
LAYER2_MIGRATION_HEAD = "l2w5_0001"
LAYER3_CURATED_MIGRATION_HEAD = "l3m01_0004"
_ENVIRONMENT_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_SECRET_KEY = re.compile(r"(?:PASSWORD|SECRET|TOKEN|API_KEY)(?:_FILE)?$")


@dataclass(frozen=True, slots=True)
class Check:
    """One developer precondition result."""

    name: str
    passed: bool
    detail: str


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
    """Inspect the toolchain without changing state."""
    checks: list[Check] = [
        Check(
            "python",
            sys.version.split()[0] == EXPECTED_PYTHON,
            f"expected {EXPECTED_PYTHON}, got {sys.version.split()[0]}",
        )
    ]
    for name, command, expected in (
        ("uv", ("uv", "--version"), EXPECTED_UV),
        ("node", ("node", "--version"), None),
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
    environment_file = PROJECT_ROOT / ".env"
    if environment_file.exists():
        violations = validate_environment_file(environment_file)
        checks.append(Check("env-file", not violations, "; ".join(violations) or "safe"))
    else:
        checks.append(Check("env-file", False, "missing .env (copy .env.example)"))
    return tuple(checks)


def migration_check() -> dict[str, object]:
    """Verify every executable migration namespace and exact supported head."""
    foundation = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "src" / "migrations" / "alembic.ini"))
    ).get_heads()
    layer1 = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "src" / "migrations" / "alembic-layer1.ini"))
    ).get_heads()
    layer2 = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "src" / "migrations" / "alembic-layer2.ini"))
    ).get_heads()
    layer3_curated = ScriptDirectory.from_config(
        Config(str(PROJECT_ROOT / "src" / "migrations" / "alembic-layer3-curated.ini"))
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
        ("uv", "run", "python", "src/scripts/check_architecture.py"),
        ("uv", "run", "python", "src/scripts/verify_contracts.py"),
        ("uv", "run", "pytest"),
    )
    for command in commands:
        run_command(command)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("doctor", "quality", "migration-check"))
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
    quality()
    print(json.dumps({"ok": True, "command": arguments.command}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
