"""Load the forward-only L3-M03 graph migrations from ``src/migrations/layer3/graph``.

``manifest.json`` lists the ordered versions; each ``versions/<version>.py`` exposes a
``STATEMENTS`` tuple. A version's checksum is the SHA-256 of its source file with normalized line
endings, so an edited, already-applied migration is detected by the ledger (checksum mismatch).

Neo4j refuses schema and data writes in one transaction, so every statement runs in its own
auto-commit transaction; constraints use ``IF NOT EXISTS`` and the ledger node is written last,
which makes a re-run after a partial failure converge.
"""

from __future__ import annotations

import ast
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from .driver import Neo4jRuntime
from .migrations import GraphMigration, GraphMigrationRunner

DEFAULT_GRAPH_MIGRATION_ROOT = Path("src/migrations/layer3/graph")


def _statements(source: str, path: Path) -> tuple[str, ...]:
    """Read the literal ``STATEMENTS`` tuple without executing the migration module."""
    for node in ast.parse(source, filename=str(path)).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "STATEMENTS" for target in node.targets
        ):
            value = ast.literal_eval(node.value)
            if not isinstance(value, tuple) or not all(isinstance(item, str) for item in value):
                raise ValueError(f"graph migration {path.name} STATEMENTS must be a str tuple")
            return value
    raise ValueError(f"graph migration {path.name} has no STATEMENTS")


def load_graph_migrations(
    root: Path = DEFAULT_GRAPH_MIGRATION_ROOT,
) -> tuple[GraphMigration, ...]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("module") != "L3-M03" or manifest.get("forward_only") is not True:
        raise ValueError("graph migration manifest is not the forward-only L3-M03 ledger")
    migrations: list[GraphMigration] = []
    for entry in manifest["versions"]:
        version = str(entry["version"])
        path = root / "versions" / f"{version}.py"
        source = path.read_bytes().replace(b"\r\n", b"\n")
        migrations.append(
            GraphMigration(
                version,
                sha256(source).hexdigest(),
                _statements(source.decode("utf-8"), path),
            )
        )
    versions = [migration.version for migration in migrations]
    if not versions or versions != sorted(versions) or len(set(versions)) != len(versions):
        raise ValueError("graph migration versions must be unique and ordered")
    return tuple(migrations)


def expected_graph_head(root: Path = DEFAULT_GRAPH_MIGRATION_ROOT) -> str:
    return load_graph_migrations(root)[-1].version


class _AutoCommitRunner:
    """Run each query as its own auto-commit transaction and fully consume its result."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def run(self, query: str, **parameters: object) -> object:
        return _Consumed(self._session.run(query, **parameters))


class _Consumed:
    def __init__(self, result: Any) -> None:
        self._record = result.single()

    def single(self) -> Any:
        return self._record


def apply_graph_migrations(
    runtime: Neo4jRuntime, migrations: tuple[GraphMigration, ...] | None = None
) -> tuple[str, ...]:
    """Apply every pending migration; returns the versions applied by this call."""
    selected = load_graph_migrations() if migrations is None else migrations
    with runtime.driver.session(database=runtime.database) as session:
        return GraphMigrationRunner(selected).apply(_AutoCommitRunner(session))


def applied_graph_versions(runtime: Neo4jRuntime) -> dict[str, str]:
    """Ledger contents (version → checksum); empty when nothing is applied yet."""

    def read(transaction: Any) -> dict[str, str]:
        rows = transaction.run(
            "MATCH (m:L3M03Migration) RETURN m.version AS version, m.checksum AS checksum"
        )
        return {str(row["version"]): str(row["checksum"]) for row in rows}

    return runtime.execute_read(read)


def graph_migration_status(
    runtime: Neo4jRuntime, migrations: tuple[GraphMigration, ...] | None = None
) -> str:
    """``AVAILABLE`` only when every expected version is applied with the expected checksum."""
    selected = load_graph_migrations() if migrations is None else migrations
    applied = applied_graph_versions(runtime)
    for migration in selected:
        checksum = applied.get(migration.version)
        if checksum is None:
            return "NOT_MIGRATED"
        if checksum != migration.checksum:
            return "CHECKSUM_MISMATCH"
    return "AVAILABLE"


__all__ = [
    "DEFAULT_GRAPH_MIGRATION_ROOT",
    "applied_graph_versions",
    "apply_graph_migrations",
    "expected_graph_head",
    "graph_migration_status",
    "load_graph_migrations",
]
