from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Engine, create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from .models import LAYER3_CATALOG_SCHEMA

Capability = Literal["NOT_CONFIGURED", "NOT_MIGRATED", "DEGRADED", "AVAILABLE"]


@dataclass(frozen=True, slots=True)
class CatalogRuntime:
    capability: Capability
    engine: Engine | None = None
    sessions: sessionmaker[Session] | None = None
    safe_error_code: str | None = None


def build_catalog_runtime(
    database_url: str | None, *, pool_size: int = 5, max_overflow: int = 5
) -> CatalogRuntime:
    if not database_url:
        return CatalogRuntime("NOT_CONFIGURED")
    try:
        engine = create_engine(
            database_url, pool_pre_ping=True, pool_size=pool_size, max_overflow=max_overflow
        )
        if not inspect(engine).has_schema(LAYER3_CATALOG_SCHEMA):
            engine.dispose()
            return CatalogRuntime("NOT_MIGRATED")
        return CatalogRuntime("AVAILABLE", engine, sessionmaker(engine, expire_on_commit=False))
    except Exception:
        return CatalogRuntime("DEGRADED", safe_error_code="CATALOG_DATABASE_UNAVAILABLE")


__all__ = ["Capability", "CatalogRuntime", "build_catalog_runtime"]
