"""Safely reset application-owned operational data across PostgreSQL, Redis and local runtime."""

from __future__ import annotations

import argparse
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from redis import Redis
from sqlalchemy import Connection, create_engine, inspect, text

from data_platform.foundation.infrastructure.configuration import settings as configuration

OWNED_SCHEMAS = ("platform_core", "layer1_integration", "layer2_processing")
MIGRATION_TABLES = {
    ("public", "alembic_version_foundation"),
    ("layer1_integration", "alembic_version_layer1"),
    ("layer2_processing", "alembic_version_layer2"),
}
PUBLIC_RESET_TABLES = {
    "customers",
    "orders",
    "order_items",
    "demo_customers",
    "demo_orders",
    "demo_order_items",
}
CONFIRMATION = "DELETE_OLD_RUNTIME_DATA"
# Layer 1 source registry (L1-M01): connector configuration and its audit
# history.  ``--keep-sources`` preserves it together with the encrypted source
# credentials so a fresh run only needs new discovery/validation/manifests.
SOURCE_REGISTRY_SCHEMA = "layer1_integration"
SOURCE_REGISTRY_PREFIX = "m01_"


@dataclass(frozen=True, slots=True)
class FileInventory:
    files: int
    bytes: int
    inaccessible_paths: int


def _quote(connection: Connection, value: str) -> str:
    return connection.dialect.identifier_preparer.quote(value)


def _is_source_registry(table: tuple[str, str]) -> bool:
    schema, name = table
    return schema == SOURCE_REGISTRY_SCHEMA and name.startswith(SOURCE_REGISTRY_PREFIX)


def _owned_tables(
    connection: Connection, *, keep_sources: bool = False
) -> tuple[tuple[str, str], ...]:
    inspector = inspect(connection)
    tables: list[tuple[str, str]] = []
    for schema in OWNED_SCHEMAS:
        tables.extend((schema, name) for name in inspector.get_table_names(schema=schema))
    public = set(inspector.get_table_names(schema="public"))
    tables.extend(("public", name) for name in sorted(public & PUBLIC_RESET_TABLES))
    return tuple(
        sorted(
            item
            for item in tables
            if item not in MIGRATION_TABLES and not (keep_sources and _is_source_registry(item))
        )
    )


def _row_counts(connection: Connection, tables: tuple[tuple[str, str], ...]) -> dict[str, int]:
    if not tables:
        return {}
    queries = []
    for schema, table in tables:
        qualified = f"{_quote(connection, schema)}.{_quote(connection, table)}"
        label = f"{schema}.{table}".replace("'", "''")
        # Identifiers come only from database introspection and are dialect-quoted above.
        queries.append(
            f"SELECT '{label}' AS relation, count(1) AS rows FROM {qualified}"  # noqa: S608
        )
    return dict(connection.execute(text(" UNION ALL ".join(queries))).all())


def _inventory(path: Path | None) -> FileInventory:
    if path is None or not path.exists():
        return FileInventory(0, 0, 0)
    errors: list[OSError] = []
    file_count = 0
    byte_count = 0
    for root, _, files in os.walk(path, onerror=errors.append):
        for name in files:
            file_count += 1
            try:
                byte_count += (Path(root) / name).stat().st_size
            except OSError as error:
                errors.append(error)
    return FileInventory(file_count, byte_count, len(errors))


def _assert_workspace_target(workspace: Path, target: Path) -> None:
    resolved = target.resolve()
    if resolved == workspace or not resolved.is_relative_to(workspace):
        raise RuntimeError(f"unsafe cleanup target: {resolved}")


def _clear_directory(workspace: Path, target: Path | None) -> None:
    if target is None or not target.exists():
        return
    _assert_workspace_target(workspace, target)
    for item in target.iterdir():
        if item.is_dir() and not item.is_symlink():
            shutil.rmtree(item)
        else:
            item.unlink()


def _print_summary(
    counts: dict[str, int], redis_keys: int, runtime: FileInventory, credentials: FileInventory
) -> None:
    nonempty = {name: count for name, count in counts.items() if count}
    print(f"postgres_tables={len(counts)}")
    print(f"postgres_nonempty_tables={len(nonempty)}")
    print(f"postgres_rows={sum(counts.values())}")
    print(f"redis_keys={redis_keys}")
    print(f"runtime_files={runtime.files}")
    print(f"runtime_bytes={runtime.bytes}")
    print(f"runtime_inaccessible_paths={runtime.inaccessible_paths}")
    print(f"source_credential_files={credentials.files}")
    print(f"source_credential_bytes={credentials.bytes}")
    print(f"source_credential_inaccessible_paths={credentials.inaccessible_paths}")
    for name, count in sorted(nonempty.items()):
        print(f"row_count\t{name}\t{count}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    parser.add_argument(
        "--keep-sources",
        action="store_true",
        help="preserve Layer 1 source registry rows (m01_*) and encrypted source credentials",
    )
    parser.add_argument(
        "--skip-local-files",
        action="store_true",
        help="reset PostgreSQL and Redis only; leave .runtime/credential files untouched",
    )
    arguments = parser.parse_args()
    if arguments.apply and arguments.confirm != CONFIRMATION:
        parser.error(f"--apply requires --confirm {CONFIRMATION}")

    workspace = Path.cwd().resolve()
    settings = configuration.EnvironmentConfiguration()
    runtime_root = (workspace / ".runtime").resolve()
    credential_records = (
        settings.credential_store_root.resolve() / "source-credentials"
        if settings.credential_store_root is not None and not arguments.keep_sources
        else None
    )
    _assert_workspace_target(workspace, runtime_root)
    if credential_records is not None:
        _assert_workspace_target(workspace, credential_records)

    engine = create_engine(settings.operational_database_url())
    redis = Redis.from_url(
        settings.broker_connection_url().get_secret_value(),
        socket_connect_timeout=5,
        socket_timeout=5,
        decode_responses=False,
    )
    try:
        with engine.connect() as connection:
            tables = _owned_tables(connection, keep_sources=arguments.keep_sources)
            before_counts = _row_counts(connection, tables)
        if arguments.keep_sources:
            print(f"kept_source_registry={SOURCE_REGISTRY_SCHEMA}.{SOURCE_REGISTRY_PREFIX}*")
        before_redis = int(redis.dbsize())
        before_runtime = _inventory(runtime_root)
        before_credentials = _inventory(credential_records)
        _print_summary(before_counts, before_redis, before_runtime, before_credentials)

        if not arguments.apply:
            print("mode=DRY_RUN")
            return

        with engine.begin() as connection:
            qualified = ", ".join(
                f"{_quote(connection, schema)}.{_quote(connection, table)}"
                for schema, table in tables
            )
            if qualified:
                connection.execute(text(f"TRUNCATE TABLE {qualified} RESTART IDENTITY CASCADE"))
        redis.flushdb(asynchronous=False)
        if not arguments.skip_local_files:
            _clear_directory(workspace, runtime_root)
            _clear_directory(workspace, credential_records)

        with engine.connect() as connection:
            after_counts = _row_counts(connection, tables)
        after_redis = int(redis.dbsize())
        after_runtime = _inventory(runtime_root)
        after_credentials = _inventory(credential_records)
        _print_summary(after_counts, after_redis, after_runtime, after_credentials)
        dirty = bool(any(after_counts.values()) or after_redis)
        if not arguments.skip_local_files:
            dirty = dirty or bool(
                after_runtime.files
                or after_runtime.inaccessible_paths
                or after_credentials.files
                or after_credentials.inaccessible_paths
            )
        if dirty:
            raise RuntimeError("operational reset verification failed")
        print("mode=APPLIED")
        print("verification=CLEAN")
    finally:
        redis.close()
        engine.dispose()


if __name__ == "__main__":
    main()
