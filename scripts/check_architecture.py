"""Executable AST checks for shared, Foundation, and Layer 1 boundaries."""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
from collections.abc import Iterable, Sequence
from contextlib import suppress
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
_FRAMEWORK_FREE_PARTS = (("shared", "kernel"),)
_LAYER_OWNER = re.compile(r"^layer[1-5]$")
_FOUNDATION_ALLOWED_DEPENDENCIES: dict[str, frozenset[str]] = {
    "api": frozenset({"api", "application", "contracts"}),
    "application": frozenset({"application", "contracts"}),
    "contracts": frozenset({"contracts"}),
    "infrastructure": frozenset({"application", "contracts", "infrastructure"}),
    "workers": frozenset({"application", "contracts", "workers"}),
}


@dataclass(frozen=True, slots=True, order=True)
class ArchitectureViolation:
    """One stable, value-free architecture diagnostic."""

    path: str
    line: int
    rule: str
    imported_module: str


def _imports(
    tree: ast.AST, *, source_module: str | None, source_is_package: bool
) -> Iterable[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            imported = node.module or ""
            if node.level and source_module:
                package = source_module if source_is_package else source_module.rpartition(".")[0]
                with suppress(ImportError, ValueError):
                    imported = importlib.util.resolve_name(f"{'.' * node.level}{imported}", package)
            if not imported:
                continue
            imported_parts = _module_parts(imported)
            owner_root = _platform_owner(imported_parts) is not None and len(imported_parts) == 2
            if not owner_root:
                yield node.lineno, imported
                continue
            yielded: set[str] = set()
            for alias in node.names:
                if alias.name in {
                    "api",
                    "application",
                    "contracts",
                    "domain",
                    "infrastructure",
                    "workers",
                }:
                    target = f"{imported}.{alias.name}"
                else:
                    target = imported
                if target not in yielded:
                    yielded.add(target)
                    yield node.lineno, target


def _relative(path: Path, project_root: Path) -> str:
    try:
        return path.resolve().relative_to(project_root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _declared_module(tree: ast.Module) -> str | None:
    """Read a static logical-module declaration used by non-production fixtures."""
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if (
            isinstance(target, ast.Name)
            and target.id == "__architecture_module__"
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            return node.value.value
    return None


def _source_module(path: Path, tree: ast.Module, project_root: Path) -> str | None:
    source_root = project_root.resolve() / "src"
    try:
        relative = path.resolve().relative_to(source_root)
    except ValueError:
        return _declared_module(tree)
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _module_parts(module: str | None) -> tuple[str, ...]:
    return tuple(module.split(".")) if module else ()


def _platform_owner(parts: tuple[str, ...]) -> str | None:
    if len(parts) < 2 or parts[0] != "data_platform":
        return None
    owner = parts[1]
    return owner if owner == "foundation" or _LAYER_OWNER.fullmatch(owner) else None


def _owner_area(parts: tuple[str, ...]) -> str | None:
    return parts[2] if len(parts) >= 3 else None


def _framework_free(module_parts: tuple[str, ...], path_parts: tuple[str, ...]) -> bool:
    if any(
        any(path_parts[index : index + len(scope)] == scope for index in range(len(path_parts)))
        for scope in _FRAMEWORK_FREE_PARTS
    ):
        return True
    owner = _platform_owner(module_parts)
    return owner is not None and _owner_area(module_parts) in {"application", "domain"}


def _foundation_dependency_is_reversed(
    source_parts: tuple[str, ...], imported_parts: tuple[str, ...]
) -> bool:
    if _platform_owner(source_parts) != "foundation":
        return False
    if _platform_owner(imported_parts) != "foundation":
        return False
    source_area = _owner_area(source_parts)
    target_area = _owner_area(imported_parts)
    if source_area is None or target_area is None:
        return False
    allowed = _FOUNDATION_ALLOWED_DEPENDENCIES.get(source_area)
    return allowed is not None and target_area not in allowed


def _cross_layer_internal_import(
    source_parts: tuple[str, ...], imported_parts: tuple[str, ...]
) -> bool:
    source_owner = _platform_owner(source_parts)
    target_owner = _platform_owner(imported_parts)
    if source_owner is None or target_owner is None or source_owner == target_owner:
        return False
    return _owner_area(imported_parts) != "contracts"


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

    path_parts = tuple(part.lower() for part in path.parts)
    source_module = _source_module(path, tree, project_root)
    source_parts = _module_parts(source_module)
    framework_free = _framework_free(source_parts, path_parts)
    violations: list[ArchitectureViolation] = []
    for line, imported in _imports(
        tree, source_module=source_module, source_is_package=path.name == "__init__.py"
    ):
        imported_parts = _module_parts(imported)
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
        if _foundation_dependency_is_reversed(source_parts, imported_parts):
            violations.append(
                ArchitectureViolation(
                    relative,
                    line,
                    "ARCH004_FOUNDATION_DEPENDENCY_DIRECTION",
                    imported,
                )
            )
        if _cross_layer_internal_import(source_parts, imported_parts):
            violations.append(
                ArchitectureViolation(
                    relative,
                    line,
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    imported,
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
