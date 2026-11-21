"""Bounded database engine/session and repository assembly."""

from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
    transaction_pool_connect_args,
)

from .cursors import CursorCodec
from .projections import SqlCuratedProjectionReader
from .repositories import SqlCuratedRepository


@dataclass(frozen=True, slots=True)
class CuratedDatabaseRuntime:
    engine: Engine
    session_factory: sessionmaker[Session]
    cursor_codec: CursorCodec

    def repository(self, session: Session) -> SqlCuratedRepository:
        return SqlCuratedRepository(session)

    def projection_reader(self, session: Session) -> SqlCuratedProjectionReader:
        return SqlCuratedProjectionReader(session, self.cursor_codec)

    def capability_status(self) -> str:
        try:
            with self.engine.connect() as connection:
                present = connection.execute(
                    text("SELECT to_regclass('layer3_curated.m01_artifact_versions')")
                ).scalar_one_or_none()
            return "AVAILABLE" if present else "NOT_MIGRATED"
        except Exception:
            return "UNAVAILABLE"


def build_curated_database_runtime(
    settings: EnvironmentConfiguration,
    *,
    cursor_signing_key: bytes,
) -> CuratedDatabaseRuntime:
    if not settings.enable_layer3_curated_runtime:
        raise ValueError("Layer 3 curated runtime is not configured")
    engine = create_engine(
        settings.curated_database_url(),
        pool_size=settings.layer3_curated_pool_size,
        max_overflow=settings.layer3_curated_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_pre_ping=True,
        hide_parameters=True,
        # Supavisor transaction pooling cannot keep server-side prepared statements.
        connect_args=transaction_pool_connect_args(settings),
    )
    return CuratedDatabaseRuntime(
        engine,
        sessionmaker(bind=engine, expire_on_commit=False, class_=Session),
        CursorCodec(cursor_signing_key),
    )


__all__ = ["CuratedDatabaseRuntime", "build_curated_database_runtime"]
