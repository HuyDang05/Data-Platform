"""Reserved Alembic environment for the empty Layer 1 integration namespace."""

from __future__ import annotations

from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    Base as SourceRegistryBase,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import (
    Base as ValidationDiscoveryBase,
)

LAYER1_SCHEMA = "layer1_integration"
VERSION_TABLE = "alembic_version_layer1"
VERSION_TABLE_SCHEMA = LAYER1_SCHEMA

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = [SourceRegistryBase.metadata, ValidationDiscoveryBase.metadata]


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
    """Generate SQL for an explicitly authored future Layer 1 migration."""
    context.configure(
        url=_database_url(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_context_options(),
    )
    context.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER1_SCHEMA}")
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {LAYER1_SCHEMA}"))
    connection.commit()
    context.configure(connection=connection, **_context_options())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply an explicitly authored future Layer 1 migration."""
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
