"""Synchronous SQLAlchemy lifecycle for the foundation operational schema."""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.db.address_selection import (
    install_reachable_address_routing,
)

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


#: Minimum client-side pool for transaction pooling.  One L2 step can hold a
#: transaction-scoped advisory lock on one connection while its unit of work,
#: heartbeat and status writes use others, so a single connection deadlocks.
TRANSACTION_POOL_MIN_SIZE = 2
TRANSACTION_POOL_MIN_OVERFLOW = 4
#: Recycle pooled client connections before poolers/NAT devices silently drop
#: them; pre-ping still validates every checkout.
POOL_RECYCLE_SECONDS = 300
#: libpq TCP keepalives turn a silently dropped WAN connection into an error
#: after ~60 seconds instead of blocking a worker forever on ``recv``.
TCP_KEEPALIVE_ARGS: dict[str, object] = {
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}


def _connect_timeout_seconds(settings: EnvironmentConfiguration) -> int:
    configured = getattr(settings, "database_connect_timeout_seconds", None)
    if configured is None:
        configured = settings.health_check_timeout_seconds
    return max(1, math.ceil(configured))


def platform_connect_args(settings: EnvironmentConfiguration) -> dict[str, object]:
    """psycopg arguments every engine needs: a bounded connect, keepalives, pooler safety.

    Shared Supavisor transaction mode hands each transaction a different backend, so
    server-side prepared statements must be off (``prepared statement "_pg3_N" does not exist``).
    """
    connect_args: dict[str, object] = {
        "connect_timeout": _connect_timeout_seconds(settings),
        **TCP_KEEPALIVE_ARGS,
    }
    if settings.database_pool_mode == "transaction":
        connect_args["prepare_threshold"] = None
    return connect_args


def create_platform_engine(
    url: str | URL,
    settings: EnvironmentConfiguration,
    *,
    connect_args: Mapping[str, object] | None = None,
    **engine_options: Any,
) -> Engine:
    """The only way the platform opens a PostgreSQL engine.

    A managed pooler host publishes several addresses and some are unreachable from the client
    network; an engine without ``connect_timeout`` and address routing waits forever on a dead
    one (every runtime process hung in Layer 3 catalog start-up, 2026-11-30). Every engine
    therefore gets the bounded connect, keepalives and reachable-address routing.
    """
    options: dict[str, Any] = {
        "pool_pre_ping": True,
        "pool_recycle": POOL_RECYCLE_SECONDS,
        "hide_parameters": True,
        **engine_options,
    }
    engine = create_engine(
        url, connect_args={**platform_connect_args(settings), **dict(connect_args or {})}, **options
    )
    if isinstance(engine, Engine):
        install_reachable_address_routing(engine, engine.url.host, engine.url.port)
    return engine


def create_database_runtime(settings: EnvironmentConfiguration) -> DatabaseRuntime:
    """Create a sync operational DB runtime without leaking connection parameters."""
    engine_options: dict[str, Any] = {}
    if settings.database_pool_mode == "transaction":
        # Client connections to the pooler are cheap and do not reserve a backend session
        # while idle, so keep a small persistent pool: opening a fresh TLS connection for every
        # short transaction (NullPool) made each DB operation pay a WAN handshake and failed
        # whole steps whenever one pooler address was slow or unreachable.
        engine_options.update(
            pool_size=max(TRANSACTION_POOL_MIN_SIZE, settings.database_pool_size),
            max_overflow=max(TRANSACTION_POOL_MIN_OVERFLOW, settings.database_max_overflow),
            pool_timeout=settings.database_pool_timeout_seconds,
        )
    else:
        engine_options.update(
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_timeout=settings.database_pool_timeout_seconds,
        )
    engine = create_platform_engine(settings.operational_database_url(), settings, **engine_options)
    return DatabaseRuntime(
        engine=engine,
        session_factory=sessionmaker(bind=engine, expire_on_commit=False),
    )
