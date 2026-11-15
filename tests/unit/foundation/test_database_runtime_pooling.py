from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.pool import NullPool

from data_platform.foundation.infrastructure.db import session as session_module


@pytest.mark.unit
def test_transaction_pooler_disables_client_pool_and_prepared_statements(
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
        database_pool_mode="transaction",
        database_pool_size=1,
        database_max_overflow=0,
        database_pool_timeout_seconds=30,
    )

    runtime = session_module.create_database_runtime(settings)

    assert runtime.engine is engine
    assert captured["poolclass"] is NullPool
    assert captured["connect_args"] == {
        "connect_timeout": 2,
        "prepare_threshold": None,
    }
    assert "pool_size" not in captured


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
        database_pool_mode="session",
        database_pool_size=1,
        database_max_overflow=0,
        database_pool_timeout_seconds=30,
    )

    session_module.create_database_runtime(settings)

    assert captured["pool_size"] == 1
    assert captured["max_overflow"] == 0
    assert captured["pool_timeout"] == 30
    assert captured["connect_args"] == {"connect_timeout": 2}
    assert "poolclass" not in captured
