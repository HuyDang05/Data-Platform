"""Safely reset application-owned operational data (PostgreSQL, Redis, Neo4j, local runtime).

Covers every layer that keeps data, so a fresh end-to-end run cannot mix with an old one:
Layer 1-2 schemas, the three Layer 3 schemas (catalog/M04, curated/M01, vector/M02), the Layer 3
knowledge graph (Neo4j, L3-M03) and the local Layer 2 content store under ``.runtime``.

Kept on purpose: Alembic version tables and the graph migration ledger (``L3M03Migration``), so
schemas stay at head and no migration has to re-run; ``.runtime/models`` (the pinned M07 dense
model, ~2 GB, which must not be re-downloaded), ``.runtime/uv-cache`` and ``.runtime/management``
(console accounts, role permissions and the session key: configuration, not run data). Source data in MongoDB /
Google Drive is never touched. Stop the Management API and workers before ``--apply``.
"""

from __future__ import annotations

import argparse
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from redis import Redis
from sqlalchemy import Connection, create_engine, inspect, text

from data_platform.foundation.infrastructure.configuration import settings as configuration

OWNED_SCHEMAS = (
    "platform_core",
    "layer1_integration",
    "layer2_processing",
    "layer3_catalog",
    "layer3_curated",
    "layer3_vector",
)
MIGRATION_TABLES = {
    ("public", "alembic_version_foundation"),
    ("layer1_integration", "alembic_version_layer1"),
    ("layer2_processing", "alembic_version_layer2"),
    ("layer3_catalog", "alembic_version_l3_m04"),
    ("layer3_curated", "alembic_version_l3_m01"),
    ("layer3_vector", "alembic_version_l3_m02"),
}
#: ``.runtime`` children that are caches or configuration, not run data (``management`` holds the
#: console accounts and role permissions; deleting it would lock everyone out of the console).
PRESERVED_RUNTIME = frozenset({"management", "models", "uv-cache"})
#: Graph label kept so the forward-only graph migrations stay applied.
GRAPH_LEDGER_LABEL = "L3M03Migration"
GRAPH_BATCH = 5000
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
#: M06 Gemini answer cache, keyed by a digest of the document lines and model profile.
#: ``--keep-model-cache`` keeps it: a rerun reuses the same answers instead of the daily quota.
MODEL_CACHE_TABLE = ("layer2_processing", "m06_invocations")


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
    connection: Connection, *, keep_sources: bool = False, keep_model_cache: bool = False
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
            if item not in MIGRATION_TABLES
            and not (keep_sources and _is_source_registry(item))
            and not (keep_model_cache and item == MODEL_CACHE_TABLE)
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
    rows = connection.execute(text(" UNION ALL ".join(queries))).all()
    return {str(relation): int(count) for relation, count in rows}


def _inventory(path: Path | None, keep: frozenset[str] = frozenset()) -> FileInventory:
    if path is None or not path.exists():
        return FileInventory(0, 0, 0)
    errors: list[OSError] = []
    file_count = 0
    byte_count = 0
    for root, directories, files in os.walk(path, onerror=errors.append):
        if Path(root) == path:
            directories[:] = [name for name in directories if name not in keep]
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


def _clear_directory(
    workspace: Path, target: Path | None, keep: frozenset[str] = frozenset()
) -> None:
    if target is None or not target.exists():
        return
    _assert_workspace_target(workspace, target)
    for item in target.iterdir():
        if item.name in keep:
            continue
        if item.is_dir() and not item.is_symlink():
            shutil.rmtree(item)
        else:
            item.unlink()


def _other_redis_clients(redis: Redis) -> int | None:
    """Connections other than this script's: API, scheduler and Celery workers still running.

    None when the server does not allow ``CLIENT LIST`` (then the check cannot be made).
    """
    try:
        own = int(cast(int, redis.client_id()))
        clients = cast(list[dict[str, Any]], redis.client_list())
        return sum(int(client.get("id", -1)) != own for client in clients)
    except Exception:  # managed Redis may forbid CLIENT commands
        return None


def _active_clients_refusal(active: int | None, *, allow: bool) -> str | None:
    """Why ``--apply`` must not run, or None. A running worker would keep writing into the
    tables right after the truncate, so an unverifiable count is refused like a positive one."""
    if allow:
        return None
    if active is None:
        return (
            "refusing to reset: could not verify that the API, scheduler and Celery workers are "
            "stopped (Redis does not allow CLIENT LIST). Stop src/scripts/dev_management.py, then "
            "rerun with --allow-active-clients."
        )
    if active:
        return (
            f"refusing to reset: {active} other Redis connection(s) are open. Stop the "
            "Management API, scheduler and Celery workers (src/scripts/dev_management.py) first."
        )
    return None


def _dbsize(redis: Redis) -> int:
    """Synchronous client: ``dbsize`` is an int (the stub also allows an awaitable)."""
    return int(cast(int, redis.dbsize()))


def _graph_runtime(settings: Any) -> Any | None:
    """The Layer 3 graph when it is configured, else None (nothing to reset there)."""
    if not settings.layer3_graph_uri or not settings.layer3_graph_username:
        return None
    from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.driver import (
        Neo4jRuntime,
    )

    return Neo4jRuntime(
        uri=settings.layer3_graph_uri,
        username=settings.layer3_graph_username,
        password=settings.layer3_graph_password().get_secret_value(),
        database=settings.layer3_graph_database,
    )


def _graph_nodes(graph: Any | None) -> int:
    if graph is None:
        return 0
    with graph.driver.session(database=graph.database) as session:
        record = session.run(
            f"MATCH (n) WHERE NOT n:{GRAPH_LEDGER_LABEL} RETURN count(n) AS nodes"
        ).single()
    return int(record["nodes"]) if record else 0


def _clear_graph(graph: Any | None) -> None:
    """Delete every graph node except the migration ledger, in bounded auto-commit batches."""
    if graph is None:
        return
    with graph.driver.session(database=graph.database) as session:
        while True:
            record = session.run(
                f"MATCH (n) WHERE NOT n:{GRAPH_LEDGER_LABEL} WITH n LIMIT $batch "
                "DETACH DELETE n RETURN count(*) AS deleted",
                batch=GRAPH_BATCH,
            ).single()
            if not record or int(record["deleted"]) == 0:
                return


def _print_summary(
    counts: dict[str, int],
    redis_keys: int,
    runtime: FileInventory,
    credentials: FileInventory,
    graph_nodes: int | None = None,
) -> None:
    nonempty = {name: count for name, count in counts.items() if count}
    print(f"postgres_tables={len(counts)}")
    print(f"postgres_nonempty_tables={len(nonempty)}")
    print(f"postgres_rows={sum(counts.values())}")
    print(f"redis_keys={redis_keys}")
    print(f"graph_nodes={'NOT_CONFIGURED' if graph_nodes is None else graph_nodes}")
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
    parser.add_argument(
        "--skip-graph",
        action="store_true",
        help="leave the Layer 3 Neo4j graph untouched (it will then hold data of the old run)",
    )
    parser.add_argument(
        "--keep-model-cache",
        action="store_true",
        help="keep the M06 Gemini answer cache (layer2_processing.m06_invocations)",
    )
    parser.add_argument(
        "--allow-active-clients",
        action="store_true",
        help=(
            "apply even though other processes are still connected to Redis, or when the server "
            "does not allow counting them (only after stopping dev_management yourself)"
        ),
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
    graph = None if arguments.skip_graph else _graph_runtime(settings)
    try:
        with engine.connect() as connection:
            tables = _owned_tables(
                connection,
                keep_sources=arguments.keep_sources,
                keep_model_cache=arguments.keep_model_cache,
            )
            before_counts = _row_counts(connection, tables)
        if arguments.keep_sources:
            print(f"kept_source_registry={SOURCE_REGISTRY_SCHEMA}.{SOURCE_REGISTRY_PREFIX}*")
        if arguments.keep_model_cache:
            print(f"kept_model_cache={'.'.join(MODEL_CACHE_TABLE)}")
        print(f"kept_runtime={','.join(sorted(PRESERVED_RUNTIME))}")
        before_redis = _dbsize(redis)
        before_runtime = _inventory(runtime_root, PRESERVED_RUNTIME)
        before_credentials = _inventory(credential_records)
        before_graph = None if graph is None else _graph_nodes(graph)
        _print_summary(
            before_counts, before_redis, before_runtime, before_credentials, before_graph
        )
        active = _other_redis_clients(redis)
        print(f"other_redis_clients={'UNKNOWN' if active is None else active}")

        if not arguments.apply:
            print("mode=DRY_RUN")
            return
        refusal = _active_clients_refusal(active, allow=arguments.allow_active_clients)
        if refusal is not None:
            raise SystemExit(refusal)

        with engine.begin() as connection:
            qualified = ", ".join(
                f"{_quote(connection, schema)}.{_quote(connection, table)}"
                for schema, table in tables
            )
            if qualified:
                connection.execute(text(f"TRUNCATE TABLE {qualified} RESTART IDENTITY CASCADE"))
        redis.flushdb(asynchronous=False)
        _clear_graph(graph)
        if not arguments.skip_local_files:
            _clear_directory(workspace, runtime_root, PRESERVED_RUNTIME)
            _clear_directory(workspace, credential_records)

        with engine.connect() as connection:
            after_counts = _row_counts(connection, tables)
        after_redis = _dbsize(redis)
        after_runtime = _inventory(runtime_root, PRESERVED_RUNTIME)
        after_credentials = _inventory(credential_records)
        after_graph = None if graph is None else _graph_nodes(graph)
        _print_summary(after_counts, after_redis, after_runtime, after_credentials, after_graph)
        dirty = bool(any(after_counts.values()) or after_redis or after_graph)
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
        if graph is not None:
            graph.close()


if __name__ == "__main__":
    main()
