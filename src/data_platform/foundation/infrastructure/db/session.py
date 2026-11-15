"""Synchronous SQLAlchemy lifecycle for the foundation operational schema."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

PLATFORM_SCHEMA = "platform_core"


class Base(DeclarativeBase):
    """Declarative base owned by the foundation migration namespace."""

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
    connect_args: dict[str, object] = {
        "connect_timeout": max(1, math.ceil(settings.health_check_timeout_seconds))
    }
    engine_options: dict[str, object] = {
        "pool_pre_ping": True,
        "hide_parameters": True,
    }
    if settings.database_pool_mode == "transaction":
        # Shared Supavisor transaction mode does not support prepared
        # statements.  NullPool also prevents every long-lived local worker
        # from reserving one session while it is idle.
        connect_args["prepare_threshold"] = None
        engine_options["poolclass"] = NullPool
    else:
        engine_options.update(
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_timeout=settings.database_pool_timeout_seconds,
        )
    engine = create_engine(
        settings.operational_database_url(),
        connect_args=connect_args,
        **engine_options,
    )
    return DatabaseRuntime(
        engine=engine,
        session_factory=sessionmaker(bind=engine, expire_on_commit=False),
    )
