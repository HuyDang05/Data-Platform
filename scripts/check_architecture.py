"""Executable AST checks for the F000 dependency boundaries."""

from __future__ import annotations

import argparse
import ast
import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src" / "data_platform"

_FRAMEWORK_ROOTS = frozenset(
    {
        "alembic",
        "celery",
        "fastapi",
        "psycopg",
        "pydantic",
        "pydantic_settings",
        "redis",
        "sqlalchemy",
        "starlette",
        "uvicorn",
    }
)
_FRAMEWORK_FREE_PARTS = (
    ("shared", "kernel"),
    ("foundation", "application"),
)


@dataclass(frozen=True, slots=True, order=True)
class ArchitectureViolation:
    """One stable, value-free architecture diagnostic."""

    path: str
    line: int
    rule: str
    imported_module: str


def _imports(tree: ast.AST) -> Iterable[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.lineno, node.module


def _relative(path: Path, project_root: Path) -> str:
    try:
        return path.resolve().relative_to(project_root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def check_file(
    path: Path, *, project_root: Path = PROJECT_ROOT
) -> tuple[ArchitectureViolation, ...]:
    """Check one file without importing or executing it."""
    relative = _relative(path, project_root)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
    except (OSError, SyntaxError) as error:
        line = error.lineno if isinstance(error, SyntaxError) and error.lineno else 1
        return (ArchitectureViolation(relative, line, "ARCH001_PARSEABLE_SOURCE", "<syntax>"),)

    parts = tuple(part.lower() for part in path.parts)
    framework_free = any(
        any(parts[index : index + len(scope)] == scope for index in range(len(parts)))
        for scope in _FRAMEWORK_FREE_PARTS
    )
    violations: list[ArchitectureViolation] = []
    for line, imported in _imports(tree):
        root = imported.split(".", 1)[0]
        if framework_free and root in _FRAMEWORK_ROOTS:
            violations.append(
                ArchitectureViolation(relative, line, "ARCH002_FRAMEWORK_FREE_CORE", imported)
            )
        if imported == "data_platform.bootstrap" or imported.startswith("data_platform.bootstrap."):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH003_COMPOSITION_ROOT_IS_ENTRYPOINT", imported
                )
            )
    return tuple(sorted(violations))


def check_paths(
    paths: Sequence[Path], *, project_root: Path = PROJECT_ROOT
) -> tuple[ArchitectureViolation, ...]:
    """Check Python files below explicit paths in deterministic order."""
    files: set[Path] = set()
    for path in paths:
        if path.is_file() and path.suffix == ".py":
            files.add(path.resolve())
        elif path.is_dir():
            files.update(candidate.resolve() for candidate in path.rglob("*.py"))
    violations: list[ArchitectureViolation] = []
    for path in sorted(files):
        violations.extend(check_file(path, project_root=project_root))
    return tuple(sorted(violations))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, default=[SOURCE_ROOT])
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    paths = tuple(arguments.paths) or (SOURCE_ROOT,)
    violations = check_paths(paths)
    if arguments.json:
        print(json.dumps({"ok": not violations, "violations": [asdict(v) for v in violations]}))
    elif violations:
        for violation in violations:
            print(
                f"{violation.path}:{violation.line}: {violation.rule}: {violation.imported_module}"
            )
    else:
        print("Architecture checks passed")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
