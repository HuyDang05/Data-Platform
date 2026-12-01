"""Forward-only idempotent graph migration ledger."""

from dataclasses import dataclass
from typing import Protocol


class QueryRunner(Protocol):
    def run(self, query: str, **parameters: object) -> object: ...


@dataclass(frozen=True, slots=True)
class GraphMigration:
    version: str
    checksum: str
    statements: tuple[str, ...]


LEDGER_CONSTRAINT = (
    "CREATE CONSTRAINT l3m03_migration_version IF NOT EXISTS "
    "FOR (m:L3M03Migration) REQUIRE m.version IS UNIQUE"
)


class GraphMigrationRunner:
    def __init__(self, migrations: tuple[GraphMigration, ...]) -> None:
        self._migrations = migrations

    def apply(self, transaction: QueryRunner) -> tuple[str, ...]:
        transaction.run(LEDGER_CONSTRAINT)
        applied: list[str] = []
        for migration in self._migrations:
            existing = transaction.run(
                "MATCH (m:L3M03Migration {version: $version}) RETURN m.checksum AS checksum",
                version=migration.version,
            )
            record = existing.single() if hasattr(existing, "single") else None
            if record is not None:
                if record["checksum"] != migration.checksum:
                    raise ValueError("graph migration checksum mismatch")
                continue
            for statement in migration.statements:
                transaction.run(statement)
            transaction.run(
                "CREATE (:L3M03Migration {version: $version, checksum: $checksum, "
                "applied_at: datetime()})",
                version=migration.version,
                checksum=migration.checksum,
            )
            applied.append(migration.version)
        return tuple(applied)


__all__ = ["LEDGER_CONSTRAINT", "GraphMigration", "GraphMigrationRunner"]
