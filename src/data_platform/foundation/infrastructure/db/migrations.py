"""Concurrency-safe Alembic runner and foundation revision reader."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, Engine, text

from data_platform.foundation.application.use_cases.check_migration import (
    MigrationCompatibilityError,
)
from data_platform.shared.kernel.errors import PlatformError

VERSION_TABLE = "alembic_version_foundation"
VERSION_TABLE_SCHEMA = "public"
MIGRATION_ADVISORY_LOCK_KEY = 5066357627086165065
DEFAULT_LOCK_TIMEOUT_SECONDS = 10.0
DEFAULT_OVERALL_TIMEOUT_SECONDS = 60.0


class MigrationLockTimeout(PlatformError):
    """Raised when another migration session owns the lock beyond the budget."""


class MigrationExecutionFailed(PlatformError):
    """Raised when Alembic cannot safely apply the requested upgrade."""


@dataclass(frozen=True, slots=True)
class MigrationRunResult:
    """Sanitized outcome of one locked upgrade."""

    status: str
    applied: bool
    previous_heads: frozenset[str]
    current_heads: frozenset[str]
    expected_heads: frozenset[str]
    lock_wait_ms: int
    elapsed_ms: int

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "applied": self.applied,
            "previous_heads": sorted(self.previous_heads),
            "current_heads": sorted(self.current_heads),
            "expected_heads": sorted(self.expected_heads),
            "lock_wait_ms": self.lock_wait_ms,
            "elapsed_ms": self.elapsed_ms,
        }


def _existing_tables(connection: Connection, table_names: tuple[str, ...]) -> tuple[str, ...]:
    """Which of the version tables exist, resolved in a single statement."""
    columns = ", ".join(f"to_regclass(:t{index}) IS NOT NULL" for index in range(len(table_names)))
    row = connection.execute(
        text(f"SELECT {columns}"),
        {f"t{index}": name for index, name in enumerate(table_names)},
    ).one()
    return tuple(name for name, exists in zip(table_names, row, strict=True) if exists)


def _read_heads(
    connection: Connection,
    *,
    version_table: str = VERSION_TABLE,
    version_table_schema: str = VERSION_TABLE_SCHEMA,
) -> frozenset[str]:
    table_name = f"{version_table_schema}.{version_table}"
    exists = connection.execute(
        text("SELECT to_regclass(:table_name)"), {"table_name": table_name}
    ).scalar()
    if exists is None:
        return frozenset()
    rows = connection.execute(text(f"SELECT version_num FROM {table_name}"))  # noqa: S608  # nosec B608  # constant table name
    return frozenset(str(value) for value in rows.scalars())


class SqlMigrationHeadReader:
    """Read foundation heads through the operational database engine only."""

    def __init__(
        self,
        engine: Engine,
        *,
        version_table: str = VERSION_TABLE,
        version_table_schema: str = VERSION_TABLE_SCHEMA,
    ) -> None:
        self._engine = engine
        self._version_table = version_table
        self._version_table_schema = version_table_schema

    def read_current_heads(self) -> frozenset[str]:
        with self._engine.connect() as connection:
            return _read_heads(
                connection,
                version_table=self._version_table,
                version_table_schema=self._version_table_schema,
            )

    @property
    def qualified_table(self) -> str:
        return f"{self._version_table_schema}.{self._version_table}"


class MigrationRunner:
    """Hold one session advisory lock across a bounded Alembic upgrade."""

    def __init__(
        self,
        engine: Engine,
        *,
        alembic_config_path: Path = Path("src/migrations/alembic.ini"),
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
        version_table: str = VERSION_TABLE,
        version_table_schema: str = VERSION_TABLE_SCHEMA,
        owner_label: str = "Foundation",
    ) -> None:
        if not 0 < lock_timeout_seconds <= 10:
            raise ValueError("migration lock timeout must be within 10 seconds")
        if not lock_timeout_seconds < overall_timeout_seconds <= 60:
            raise ValueError("migration overall timeout must exceed lock timeout and be at most 60")
        self._engine = engine
        self._config_path = alembic_config_path
        self._lock_timeout_seconds = lock_timeout_seconds
        self._overall_timeout_seconds = overall_timeout_seconds
        self._version_table = version_table
        self._version_table_schema = version_table_schema
        self._owner_label = owner_label

    def upgrade(self) -> MigrationRunResult:
        started = time.monotonic()
        with self._engine.connect() as connection:
            locked = False
            try:
                lock_wait_started = time.monotonic()
                locked = self._acquire_lock(connection, lock_wait_started)
                lock_wait_ms = round((time.monotonic() - lock_wait_started) * 1000)
                before = _read_heads(
                    connection,
                    version_table=self._version_table,
                    version_table_schema=self._version_table_schema,
                )
                # End the implicit read transaction so Alembic owns and commits its upgrade.
                connection.commit()
                config = self._alembic_config(connection)
                self._validate_known_heads(config, before)
                remaining_ms = max(
                    1,
                    round((self._overall_timeout_seconds - (time.monotonic() - started)) * 1000),
                )
                connection.execute(
                    text(
                        "SELECT "
                        "set_config('statement_timeout', :timeout, false), "
                        "set_config('transaction_timeout', :timeout, false)"
                    ),
                    {"timeout": f"{remaining_ms}ms"},
                )
                connection.commit()
                try:
                    command.upgrade(config, "head")
                except MigrationCompatibilityError:
                    raise
                except Exception as error:
                    raise MigrationExecutionFailed(
                        code="MIGRATION_UPGRADE_FAILED",
                        message=f"{self._owner_label} migration upgrade failed",
                        retryable=False,
                        details={
                            "current_revision": ",".join(sorted(before)) or None,
                            "expected_revision": self._expected_head(config),
                        },
                    ) from error
                # A provided connection may leave transaction ownership to its caller.
                connection.commit()
                after = _read_heads(
                    connection,
                    version_table=self._version_table,
                    version_table_schema=self._version_table_schema,
                )
                expected = frozenset({self._expected_head(config)})
                if after != expected:
                    raise MigrationExecutionFailed(
                        code="MIGRATION_INCOMPATIBLE",
                        message=(
                            f"{self._owner_label} migration did not reach the supported revision"
                        ),
                        retryable=False,
                        details={
                            "current_revision": ",".join(sorted(after)) or None,
                            "expected_revision": ",".join(sorted(expected)),
                        },
                    )
                elapsed_ms = round((time.monotonic() - started) * 1000)
                if elapsed_ms > round(self._overall_timeout_seconds * 1000):
                    raise MigrationExecutionFailed(
                        code="MIGRATION_TIMEOUT",
                        message="Foundation migration exceeded its overall budget",
                        retryable=True,
                    )
                return MigrationRunResult(
                    status="succeeded",
                    applied=before != after,
                    previous_heads=before,
                    current_heads=after,
                    expected_heads=expected,
                    lock_wait_ms=lock_wait_ms,
                    elapsed_ms=elapsed_ms,
                )
            finally:
                if locked:
                    self._release_lock(connection)

    def _acquire_lock(self, connection: Connection, started: float) -> bool:
        while time.monotonic() - started < self._lock_timeout_seconds:
            acquired = connection.execute(
                text("SELECT pg_try_advisory_lock(:lock_key)"),
                {"lock_key": MIGRATION_ADVISORY_LOCK_KEY},
            ).scalar_one()
            connection.commit()
            if acquired is True:
                return True
            time.sleep(0.1)
        raise MigrationLockTimeout(
            code="MIGRATION_LOCK_TIMEOUT",
            message="Foundation migration lock was not acquired within 10 seconds",
            retryable=True,
        )

    @staticmethod
    def _release_lock(connection: Connection) -> None:
        try:
            connection.rollback()
            connection.execute(
                text("SELECT pg_advisory_unlock(:lock_key)"),
                {"lock_key": MIGRATION_ADVISORY_LOCK_KEY},
            )
            connection.commit()
        except Exception:
            connection.rollback()

    def _alembic_config(self, connection: Connection) -> Config:
        config = Config(str(self._config_path))
        config.attributes["connection"] = connection
        return config

    @staticmethod
    def _expected_head(config: Config) -> str:
        heads = ScriptDirectory.from_config(config).get_heads()
        if len(heads) != 1:
            raise MigrationExecutionFailed(
                code="MIGRATION_SCRIPT_HEADS_INVALID",
                message="Foundation migration scripts must expose exactly one head",
                retryable=False,
            )
        return heads[0]

    @classmethod
    def _validate_known_heads(cls, config: Config, current_heads: frozenset[str]) -> None:
        script = ScriptDirectory.from_config(config)
        unknown: list[str] = []
        for head in current_heads:
            try:
                revision = script.get_revision(head)
            except Exception:
                revision = None
            if revision is None:
                unknown.append(head)
        if unknown:
            raise MigrationCompatibilityError(
                code="MIGRATION_INCOMPATIBLE",
                message="Foundation migration revision is not recognized by this build",
                retryable=False,
                details={
                    "current_revision": ",".join(sorted(current_heads)),
                    "expected_revision": cls._expected_head(config),
                },
            )


class SqlLayer1MigrationHeadReader(SqlMigrationHeadReader):
    """Read the isolated Layer 1 migration head."""

    def __init__(self, engine: Engine) -> None:
        super().__init__(
            engine,
            version_table="alembic_version_layer1",
            version_table_schema="layer1_integration",
        )


class SqlLayer2MigrationHeadReader(SqlMigrationHeadReader):
    """Read the isolated Layer 2 M01-M05 migration head."""

    def __init__(self, engine: Engine) -> None:
        super().__init__(
            engine,
            version_table="alembic_version_layer2",
            version_table_schema="layer2_processing",
        )


class SqlLayer3CuratedMigrationHeadReader(SqlMigrationHeadReader):
    """Read the independent Layer 3 curated migration head."""

    def __init__(self, engine: Engine) -> None:
        super().__init__(
            engine,
            version_table="alembic_version_l3_m01",
            version_table_schema="layer3_curated",
        )


class SqlLayer3VectorMigrationHeadReader(SqlMigrationHeadReader):
    """Read the independent L3-M02 vector head (opt-in; see ``Layer3VectorMigrationRunner``)."""

    def __init__(self, engine: Engine) -> None:
        super().__init__(
            engine,
            version_table="alembic_version_l3_m02",
            version_table_schema="layer3_vector",
        )


class SqlLayer3CatalogMigrationHeadReader(SqlMigrationHeadReader):
    """Read the independent L3-M04 catalog head (applied by ``migrate-layer3``)."""

    def __init__(self, engine: Engine) -> None:
        super().__init__(
            engine,
            version_table="alembic_version_l3_m04",
            version_table_schema="layer3_catalog",
        )


class CombinedMigrationHeadReader:
    """Return the exact supported heads across independent namespaces.

    One connection and two statements: ``/health`` runs this inside a 2 s budget, and one
    connection per namespace (checkout, pre-ping, two queries each) used most of it.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        readers = (
            SqlMigrationHeadReader(engine),
            SqlLayer1MigrationHeadReader(engine),
            SqlLayer2MigrationHeadReader(engine),
            SqlLayer3CuratedMigrationHeadReader(engine),
            # The supported-head set includes the catalog head, so it must be read here too.
            SqlLayer3CatalogMigrationHeadReader(engine),
        )
        self._tables = tuple(reader.qualified_table for reader in readers)

    def read_current_heads(self) -> frozenset[str]:
        with self._engine.connect() as connection:
            existing = _existing_tables(connection, self._tables)
            if not existing:
                return frozenset()
            # Table names are the constants above, never request data.
            query = " UNION ALL ".join(f"SELECT version_num FROM {name}" for name in existing)  # noqa: S608  # nosec B608
            return frozenset(str(value) for value in connection.execute(text(query)).scalars())


class Layer1MigrationRunner(MigrationRunner):
    """Run the isolated Layer 1 chain with its own version table."""

    def __init__(
        self,
        engine: Engine,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(
            engine,
            alembic_config_path=Path("src/migrations/alembic-layer1.ini"),
            lock_timeout_seconds=lock_timeout_seconds,
            overall_timeout_seconds=overall_timeout_seconds,
            version_table="alembic_version_layer1",
            version_table_schema="layer1_integration",
            owner_label="Layer 1 M01/M03",
        )


class Layer2MigrationRunner(MigrationRunner):
    """Run the ordered M01-M05 Layer 2 migration chain."""

    def __init__(
        self,
        engine: Engine,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(
            engine,
            alembic_config_path=Path("src/migrations/alembic-layer2.ini"),
            lock_timeout_seconds=lock_timeout_seconds,
            overall_timeout_seconds=overall_timeout_seconds,
            version_table="alembic_version_layer2",
            version_table_schema="layer2_processing",
            owner_label="Layer 2 M01-M05",
        )


class Layer3CuratedMigrationRunner(MigrationRunner):
    """Run the isolated L3-M01 curated migration chain."""

    def __init__(
        self,
        engine: Engine,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(
            engine,
            alembic_config_path=Path("src/migrations/alembic-layer3-curated.ini"),
            lock_timeout_seconds=lock_timeout_seconds,
            overall_timeout_seconds=overall_timeout_seconds,
            version_table="alembic_version_l3_m01",
            version_table_schema="layer3_curated",
            owner_label="Layer 3 M01 Curated Data Store",
        )


class Layer3VectorMigrationRunner(MigrationRunner):
    """Run the isolated L3-M02 vector chain (``layer3_vector.alembic_version_l3_m02``).

    Opt-in: it requires the pgvector extension, so it is not part of ``OrderedMigrationRunner``
    and its head joins the supported set only after the CP00 capability gate passes.
    """

    def __init__(
        self,
        engine: Engine,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(
            engine,
            alembic_config_path=Path("src/migrations/alembic-layer3-vector.ini"),
            lock_timeout_seconds=lock_timeout_seconds,
            overall_timeout_seconds=overall_timeout_seconds,
            version_table="alembic_version_l3_m02",
            version_table_schema="layer3_vector",
            owner_label="Layer 3 M02 Vector Index",
        )


class Layer3CatalogMigrationRunner(MigrationRunner):
    """Run the isolated L3-M04 catalog chain (``layer3_catalog.alembic_version_l3_m04``).

    Opt-in like the vector chain: it is applied by the ``migrate-layer3`` role only when the
    catalog runtime is enabled, so the core supported-head gate is unchanged.
    """

    def __init__(
        self,
        engine: Engine,
        *,
        lock_timeout_seconds: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
        overall_timeout_seconds: float = DEFAULT_OVERALL_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(
            engine,
            alembic_config_path=Path("src/migrations/alembic-layer3-catalog.ini"),
            lock_timeout_seconds=lock_timeout_seconds,
            overall_timeout_seconds=overall_timeout_seconds,
            version_table="alembic_version_l3_m04",
            version_table_schema="layer3_catalog",
            owner_label="Layer 3 M04 Metadata Lineage Catalog",
        )


class OrderedMigrationRunner:
    """Apply the independent migration namespaces in dependency order."""

    def __init__(self, engine: Engine) -> None:
        self._foundation = MigrationRunner(engine)
        self._layer1 = Layer1MigrationRunner(engine)
        self._layer2 = Layer2MigrationRunner(engine)
        self._layer3_curated = Layer3CuratedMigrationRunner(engine)

    def upgrade(
        self,
    ) -> tuple[
        MigrationRunResult,
        MigrationRunResult,
        MigrationRunResult,
        MigrationRunResult,
    ]:
        return (
            self._foundation.upgrade(),
            self._layer1.upgrade(),
            self._layer2.upgrade(),
            self._layer3_curated.upgrade(),
        )
