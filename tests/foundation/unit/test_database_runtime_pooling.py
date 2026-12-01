from __future__ import annotations

from types import SimpleNamespace

import pytest

from data_platform.foundation.infrastructure.db import session as session_module

KEEPALIVES = {
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}


@pytest.mark.unit
def test_transaction_pooler_keeps_persistent_pool_without_prepared_statements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    engine = object()

    def create_engine(url: object, **options: object) -> object:
        captured.update(url=url, **options)
        return engine

    monkeypatch.setattr(session_module, "create_engine", create_engine)
    monkeypatch.setattr(session_module, "sessionmaker", lambda **_: "sessions")
    settings = SimpleNamespace(
        operational_database_url=lambda: "postgresql+psycopg://redacted",
        health_check_timeout_seconds=2,
        database_connect_timeout_seconds=10,
        database_pool_mode="transaction",
        database_pool_size=1,
        database_max_overflow=0,
        database_pool_timeout_seconds=30,
    )

    runtime = session_module.create_database_runtime(settings)

    assert runtime.engine is engine
    assert "poolclass" not in captured
    # One step can hold an advisory-lock transaction while its unit of work
    # needs another connection, so transaction mode never drops below two.
    assert captured["pool_size"] == 2
    assert captured["max_overflow"] == 4
    assert captured["pool_recycle"] == session_module.POOL_RECYCLE_SECONDS
    assert captured["pool_pre_ping"] is True
    assert captured["connect_args"] == {
        "connect_timeout": 10,
        "prepare_threshold": None,
        **KEEPALIVES,
    }


@pytest.mark.unit
def test_session_pooler_retains_bounded_application_pool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    monkeypatch.setattr(
        session_module,
        "create_engine",
        lambda url, **options: captured.update(url=url, **options) or object(),
    )
    monkeypatch.setattr(session_module, "sessionmaker", lambda **_: "sessions")
    settings = SimpleNamespace(
        operational_database_url=lambda: "postgresql+psycopg://redacted",
        health_check_timeout_seconds=2,
        database_connect_timeout_seconds=10,
        database_pool_mode="session",
        database_pool_size=1,
        database_max_overflow=0,
        database_pool_timeout_seconds=30,
    )

    session_module.create_database_runtime(settings)

    assert captured["pool_size"] == 1
    assert captured["max_overflow"] == 0
    assert captured["pool_timeout"] == 30
    assert captured["connect_args"] == {"connect_timeout": 10, **KEEPALIVES}
    assert "poolclass" not in captured


@pytest.mark.unit
def test_connect_timeout_falls_back_to_health_budget_for_legacy_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        session_module,
        "create_engine",
        lambda url, **options: captured.update(url=url, **options) or object(),
    )
    monkeypatch.setattr(session_module, "sessionmaker", lambda **_: "sessions")
    settings = SimpleNamespace(
        operational_database_url=lambda: "postgresql+psycopg://redacted",
        health_check_timeout_seconds=2,
        database_pool_mode="session",
        database_pool_size=1,
        database_max_overflow=0,
        database_pool_timeout_seconds=30,
    )

    session_module.create_database_runtime(settings)

    assert captured["connect_args"]["connect_timeout"] == 2  # type: ignore[index]


@pytest.mark.unit
def test_every_platform_engine_gets_a_bounded_connect_and_reachable_address_routing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A secondary engine (Layer 3 stores) once waited forever on a dead pooler address."""
    routed: list[tuple[object, object]] = []
    monkeypatch.setattr(
        session_module,
        "install_reachable_address_routing",
        lambda engine, host, port: routed.append((host, port)),
    )
    settings = SimpleNamespace(
        health_check_timeout_seconds=2,
        database_connect_timeout_seconds=10,
        database_pool_mode="transaction",
    )
    engine = session_module.create_platform_engine(
        "postgresql+psycopg://user:secret@aws-0-x.pooler.supabase.com:6543/postgres",
        settings,
        pool_size=3,
        connect_args={"application_name": "l3-catalog"},
    )
    try:
        assert routed == [("aws-0-x.pooler.supabase.com", 6543)]
        assert engine.pool.size() == 3
    finally:
        engine.dispose()
    assert session_module.platform_connect_args(settings) == {
        "connect_timeout": 10,
        "prepare_threshold": None,
        **KEEPALIVES,
    }


@pytest.mark.unit
def test_catalog_runtime_builds_its_engine_with_the_given_factory() -> None:
    from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
        build_catalog_runtime,
    )

    seen: dict[str, object] = {}

    def factory(url: str, **options: object) -> object:
        seen.update(url=url, **options)
        raise ConnectionError("unreachable")

    runtime = build_catalog_runtime(
        "postgresql+psycopg://h/db", pool_size=2, engine_factory=factory
    )
    assert runtime.capability == "DEGRADED"
    assert seen["url"] == "postgresql+psycopg://h/db" and seen["pool_size"] == 2
