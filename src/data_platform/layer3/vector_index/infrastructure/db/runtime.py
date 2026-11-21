"""Bounded engine/session and transaction-scoped role selection (migrator/writer/reader)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
    transaction_pool_connect_args,
)

from .capabilities import CapabilityReport, probe_capabilities
from .models import LAYER3_VECTOR_SCHEMA

Role = Literal["writer", "reader"]


@dataclass(frozen=True, slots=True)
class VectorDatabaseRuntime:
    engine: Engine
    session_factory: sessionmaker[Session]
    writer_role: str | None = None
    reader_role: str | None = None

    @contextmanager
    def session(self, role: Role) -> Iterator[Session]:
        """One session whose first statement pins the least-privilege role for the transaction."""
        session = self.session_factory()
        try:
            name = self.writer_role if role == "writer" else self.reader_role
            if name and session.get_bind().dialect.name == "postgresql":
                # Role names are validated by settings (identifier pattern); never user input.
                session.execute(text(f'SET LOCAL ROLE "{name}"'))
            yield session
        finally:
            session.close()

    def session_provider(self, role: Role) -> Callable[[], Session]:
        def provide() -> Session:
            session = self.session_factory()
            name = self.writer_role if role == "writer" else self.reader_role
            if name and session.get_bind().dialect.name == "postgresql":
                session.execute(text(f'SET LOCAL ROLE "{name}"'))
            return session

        return provide

    def capability_report(self) -> CapabilityReport:
        return probe_capabilities(self.engine)

    def schema_status(self) -> str:
        try:
            with self.engine.connect() as connection:
                present = connection.execute(
                    text("SELECT to_regclass(:name)"),
                    {"name": f"{LAYER3_VECTOR_SCHEMA}.m02_artifact_versions"},
                ).scalar_one_or_none()
            return "AVAILABLE" if present else "NOT_MIGRATED"
        except Exception:
            return "UNAVAILABLE"


def build_vector_database_runtime(settings: EnvironmentConfiguration) -> VectorDatabaseRuntime:
    if not settings.enable_layer3_vector_runtime:
        raise ValueError("Layer 3 vector runtime is not configured")
    engine = create_engine(
        settings.vector_database_url(),
        pool_size=settings.layer3_vector_pool_size,
        max_overflow=settings.layer3_vector_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_pre_ping=True,
        hide_parameters=True,
        # Supavisor transaction pooling cannot keep server-side prepared statements.
        connect_args=transaction_pool_connect_args(settings),
    )
    return VectorDatabaseRuntime(
        engine,
        sessionmaker(bind=engine, expire_on_commit=False, class_=Session),
        settings.layer3_vector_writer_role,
        settings.layer3_vector_reader_role,
    )


__all__ = ["Role", "VectorDatabaseRuntime", "build_vector_database_runtime"]
