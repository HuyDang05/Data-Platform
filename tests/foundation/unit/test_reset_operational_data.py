"""The operational reset must clear every layer's run data but never caches or migration state."""

from __future__ import annotations

from pathlib import Path

from scripts.reset_operational_data import (
    MIGRATION_TABLES,
    MODEL_CACHE_TABLE,
    OWNED_SCHEMAS,
    PRESERVED_RUNTIME,
    _active_clients_refusal,
    _clear_directory,
    _inventory,
    _owned_tables,
    _row_counts,
)
from sqlalchemy import create_engine, text


def test_every_layer_schema_is_owned_and_its_version_table_kept() -> None:
    for schema in ("layer1_integration", "layer2_processing", "layer3_catalog", "layer3_curated"):
        assert schema in OWNED_SCHEMAS
    assert "layer3_vector" in OWNED_SCHEMAS
    for version in ("alembic_version_l3_m04", "alembic_version_l3_m01", "alembic_version_l3_m02"):
        assert any(name == version for _, name in MIGRATION_TABLES)


def test_runtime_clear_keeps_the_model_cache(tmp_path: Path) -> None:
    runtime = tmp_path / ".runtime"
    (runtime / "models" / "bge-m3").mkdir(parents=True)
    (runtime / "models" / "bge-m3" / "weights.bin").write_bytes(b"w" * 10)
    (runtime / "management").mkdir()
    account_file = runtime / "management" / "access-control.json"
    account_file.write_text("{}")
    (runtime / "layer2" / "m03-public").mkdir(parents=True)
    (runtime / "layer2" / "m03-public" / "doc.json").write_text("{}")
    (runtime / "logs").mkdir()
    (runtime / "logs" / "api.log").write_text("x")

    assert "models" in PRESERVED_RUNTIME
    assert "management" in PRESERVED_RUNTIME  # console accounts survive a reset
    assert _inventory(runtime, PRESERVED_RUNTIME).files == 2
    _clear_directory(tmp_path, runtime, PRESERVED_RUNTIME)

    assert (runtime / "models" / "bge-m3" / "weights.bin").exists()
    assert account_file.read_text() == "{}"
    assert not (runtime / "layer2").exists() and not (runtime / "logs").exists()
    assert _inventory(runtime, PRESERVED_RUNTIME).files == 0


def test_model_cache_and_sources_are_kept_only_on_request(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    with engine.begin() as connection:
        for schema in (*OWNED_SCHEMAS, "public"):
            connection.execute(text(f"ATTACH DATABASE '{tmp_path / schema}.db' AS {schema}"))
        connection.execute(text("CREATE TABLE layer2_processing.m06_invocations (id INTEGER)"))
        connection.execute(text("CREATE TABLE layer2_processing.m06_artifacts (id INTEGER)"))
        connection.execute(text("CREATE TABLE layer2_processing.alembic_version_layer2 (v TEXT)"))
        connection.execute(text("CREATE TABLE layer1_integration.m01_sources (id INTEGER)"))
        connection.execute(text("CREATE TABLE layer3_curated.m01_curated_objects (id INTEGER)"))

        everything = _owned_tables(connection)
        assert MODEL_CACHE_TABLE in everything
        assert ("layer3_curated", "m01_curated_objects") in everything
        assert ("layer1_integration", "m01_sources") in everything
        assert ("layer2_processing", "alembic_version_layer2") not in everything

        kept = _owned_tables(connection, keep_sources=True, keep_model_cache=True)
        assert MODEL_CACHE_TABLE not in kept
        assert ("layer1_integration", "m01_sources") not in kept
        assert ("layer2_processing", "m06_artifacts") in kept


def test_apply_is_refused_while_other_processes_may_still_write() -> None:
    assert _active_clients_refusal(0, allow=False) is None
    refused = _active_clients_refusal(3, allow=False)
    assert refused is not None and "3 other Redis connection" in refused
    # A server that forbids CLIENT LIST cannot prove the workers are stopped: refuse too.
    unknown = _active_clients_refusal(None, allow=False)
    assert unknown is not None and "--allow-active-clients" in unknown
    assert _active_clients_refusal(None, allow=True) is None
    assert _active_clients_refusal(3, allow=True) is None


def test_row_counts_are_typed_per_relation() -> None:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE a (x INTEGER)"))
        connection.execute(text("INSERT INTO a VALUES (1), (2)"))
        assert _row_counts(connection, (("main", "a"),)) == {"main.a": 2}
        assert _row_counts(connection, ()) == {}
