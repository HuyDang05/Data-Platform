from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer2_processing.m06_semantic_enrichment.domain.identifiers import (
    SessionIdentity,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.sessions import SemanticSession
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.models import Base
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.unit_of_work import (
    SqlSemanticUnitOfWorkFactory,
)

SHA = "a" * 64


def _engine(database: Path, schema: Path) -> Engine:
    engine = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    return engine


def _factory(engine: Engine) -> SqlSemanticUnitOfWorkFactory:
    sessions: Callable[[], Session] = sessionmaker(engine, expire_on_commit=False)
    return SqlSemanticUnitOfWorkFactory(sessions)


def test_semantic_session_survives_new_engine_and_tenant_scope(tmp_path: Path) -> None:
    database, schema = tmp_path / "main.db", tmp_path / "layer2.db"
    first = _engine(database, schema)
    Base.metadata.create_all(first)
    session = SemanticSession(
        SessionIdentity("org-a", "run-1", "step-1", 0), SHA, SHA, SHA, SHA, None, 1
    )
    with _factory(first)() as uow:
        uow.store.append("sessions", "org-a", "session-1", session)
        uow.commit()
    first.dispose()

    restarted = _engine(database, schema)
    with _factory(restarted)() as uow:
        assert uow.store.get_session("org-a", "session-1") == session
        assert uow.store.get_session("org-b", "session-1") is None
    restarted.dispose()


def test_uncommitted_semantic_session_is_rolled_back(tmp_path: Path) -> None:
    engine = _engine(tmp_path / "main.db", tmp_path / "layer2.db")
    Base.metadata.create_all(engine)
    factory = _factory(engine)
    session = SemanticSession(
        SessionIdentity("org-a", "run-1", "step-1", 0), SHA, SHA, SHA, SHA, None, 1
    )
    with factory() as uow:
        uow.store.append("sessions", "org-a", "session-1", session)
    with factory() as uow:
        assert uow.store.get_session("org-a", "session-1") is None
    engine.dispose()
