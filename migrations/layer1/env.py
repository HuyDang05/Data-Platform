"""Alembic environment for the Layer 1 operational catalog schema."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.infrastructure.db.base import Base
from data_platform.layer1.infrastructure.db.models import (  # noqa: F401
    AssetIssueModel,
    DataAssetModel,
    DiscoveryScopeModel,
    MetadataVersionModel,
    OperationRequestModel,
    OperationRunModel,
    RegisteredSourceModel,
    SourceConfigurationModel,
)

LAYER1_SCHEMA = "layer1_catalog"
VERSION_TABLE = "alembic_version_layer1"
VERSION_TABLE_SCHEMA = "public"

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return configured_url
    settings = EnvironmentConfiguration()
    return settings.operational_database_url().render_as_string(hide_password=False)


def _context_options() -> dict[str, object]:
    return {
        "target_metadata": target_metadata,
        "include_schemas": True,
        "compare_type": True,
        "version_table": VERSION_TABLE,
        "version_table_schema": VERSION_TABLE_SCHEMA,
    }


def run_migrations_offline() -> None:
    """Generate Layer 1 migration SQL without creating an engine."""
    context.configure(
        url=_database_url(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_context_options(),
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, **_context_options())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply Layer 1 migrations with a short-lived, non-pooled engine."""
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
