from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from .models import LAYER3_CATALOG_SCHEMA

Capability = Literal["NOT_CONFIGURED", "NOT_MIGRATED", "DEGRADED", "AVAILABLE"]
#: The catalog head this build's repositories need (``alembic-layer3-catalog.ini``).
CATALOG_HEAD = "l3m04_0002"
CATALOG_VERSION_TABLE = "alembic_version_l3_m04"
_HEAD_QUERY = "SELECT version_num FROM layer3_catalog.alembic_version_l3_m04"


@dataclass(frozen=True, slots=True)
class CatalogRuntime:
    capability: Capability
    engine: Engine | None = None
    sessions: sessionmaker[Session] | None = None
    safe_error_code: str | None = None


def catalog_head(engine: Engine) -> str | None:
    """The applied catalog revision, or ``None`` when the schema/version table is absent."""
    inspector = inspect(engine)
    if not inspector.has_schema(LAYER3_CATALOG_SCHEMA) or not inspector.has_table(
        CATALOG_VERSION_TABLE, schema=LAYER3_CATALOG_SCHEMA
    ):
        return None
    with engine.connect() as connection:
        heads = connection.execute(text(_HEAD_QUERY)).scalars().all()
    return heads[0] if len(heads) == 1 else None


def build_catalog_runtime(
    database_url: str | None,
    *,
    pool_size: int = 5,
    max_overflow: int = 5,
    connect_args: dict[str, object] | None = None,
    engine_factory: Callable[..., Engine] | None = None,
) -> CatalogRuntime:
    """``engine_factory`` is the platform's bounded engine factory; plain SQLAlchemy in tests."""
    if not database_url:
        return CatalogRuntime("NOT_CONFIGURED")
    factory: Callable[..., Any] = engine_factory or create_engine
    try:
        engine = factory(
            database_url,
            pool_pre_ping=True,
            pool_size=pool_size,
            max_overflow=max_overflow,
            connect_args=dict(connect_args or {}),
        )
        if catalog_head(engine) != CATALOG_HEAD:
            engine.dispose()
            return CatalogRuntime("NOT_MIGRATED", safe_error_code="CATALOG_HEAD_MISMATCH")
        return CatalogRuntime("AVAILABLE", engine, sessionmaker(engine, expire_on_commit=False))
    except Exception:
        return CatalogRuntime("DEGRADED", safe_error_code="CATALOG_DATABASE_UNAVAILABLE")


__all__ = [
    "CATALOG_HEAD",
    "Capability",
    "CatalogRuntime",
    "build_catalog_runtime",
    "catalog_head",
]
