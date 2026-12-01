from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.models import Base
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.repositories import (
    StoredEnvelope,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.unit_of_work import (
    SqlM07UnitOfWork,
)


def _engine(database: Path, schema: Path) -> Engine:
    engine = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    return engine


def _factory(engine: Engine) -> Callable[[], Session]:
    return sessionmaker(engine, expire_on_commit=False)


def _value() -> StoredEnvelope:
    return StoredEnvelope(
        "org-a", "session-1", "run-1", "RUNNING", "a" * 64, 0, 1, datetime.now(UTC)
    )


def test_m07_session_survives_new_engine_and_tenant_scope(tmp_path: Path) -> None:
    database, schema = tmp_path / "main.db", tmp_path / "layer2.db"
    first = _engine(database, schema)
    Base.metadata.create_all(first)
    with SqlM07UnitOfWork(_factory(first)) as uow:
        uow.sessions.add(_value())
        uow.commit(1)
    first.dispose()

    restarted = _engine(database, schema)
    with SqlM07UnitOfWork(_factory(restarted)) as uow:
        assert uow.sessions.get("org-a", "session-1") is not None
        assert uow.sessions.get("org-b", "session-1") is None
    restarted.dispose()


def test_uncommitted_m07_session_is_rolled_back(tmp_path: Path) -> None:
    engine = _engine(tmp_path / "main.db", tmp_path / "layer2.db")
    Base.metadata.create_all(engine)
    factory = _factory(engine)
    with SqlM07UnitOfWork(factory) as uow:
        uow.sessions.add(_value())
    with SqlM07UnitOfWork(factory) as uow:
        assert uow.sessions.get("org-a", "session-1") is None
    engine.dispose()
