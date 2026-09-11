"""Synchronous SQLAlchemy lifecycle for the foundation operational schema."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

PLATFORM_SCHEMA = "platform_core"


class Base(DeclarativeBase):
    """Declarative base owned by the F000 foundation migration namespace."""

    metadata = MetaData(schema=PLATFORM_SCHEMA)


@dataclass(slots=True)
class DatabaseRuntime:
    """Explicit engine/session lifecycle composed at the application boundary."""

    engine: Engine
    session_factory: sessionmaker[Session]

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        self.engine.dispose()

    def reset_after_fork(self) -> None:
        """Replace inherited pool state before a forked worker opens a session."""
        self.engine.dispose(close=False)


def create_database_runtime(settings: EnvironmentConfiguration) -> DatabaseRuntime:
    """Create a sync operational DB runtime without leaking connection parameters."""
    engine = create_engine(
        settings.operational_database_url(),
        connect_args={"connect_timeout": max(1, math.ceil(settings.health_check_timeout_seconds))},
        pool_pre_ping=True,
        hide_parameters=True,
    )
    return DatabaseRuntime(
        engine=engine,
        session_factory=sessionmaker(bind=engine, expire_on_commit=False),
    )
