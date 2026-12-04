"""Independent Layer 2 processing and durable-publication migration namespace."""

from __future__ import annotations

from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer2_processing.artifact_store.infrastructure.db.models import (
    Base as PublicationBase,
)
from data_platform.layer2_processing.m01_processing_workflow.infrastructure.db.models import (
    Base as M01Base,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.db.models import (
    Base as M02Base,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.db.models import (
    Base as M03Base,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
    Base as M04Base,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import (
    Base as M05Base,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.models import (
    Base as M06Base,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.models import (
    Base as M07Base,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.models import (
    Base as M08Base,
)

LAYER2_SCHEMA = "layer2_processing"
VERSION_TABLE = "alembic_version_layer2"
VERSION_TABLE_SCHEMA = LAYER2_SCHEMA

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# One deterministic Layer 2 lineage with module-owned table prefixes.
target_metadata = [
    M01Base.metadata,
    M02Base.metadata,
    M03Base.metadata,
    M04Base.metadata,
    M05Base.metadata,
    M06Base.metadata,
    M07Base.metadata,
    M08Base.metadata,
    PublicationBase.metadata,
]


def _database_url() -> str:
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return configured_url
    settings = EnvironmentConfiguration()
    return settings.operational_database_url().render_as_string(hide_password=False)


def _context_options() -> dict[str, Any]:
    return {
        "target_metadata": target_metadata,
        "include_schemas": True,
        "version_table": VERSION_TABLE,
        "version_table_schema": VERSION_TABLE_SCHEMA,
    }


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_context_options(),
    )
    context.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER2_SCHEMA}")
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {LAYER2_SCHEMA}"))
    connection.commit()
    context.configure(connection=connection, **_context_options())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    provided_connection = config.attributes.get("connection")
    if isinstance(provided_connection, Connection):
        _run_migrations(provided_connection)
        return
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = _database_url()
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
        hide_parameters=True,
    )
    with connectable.connect() as connection:
        _run_migrations(connection)
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
