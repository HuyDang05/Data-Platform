"""Independent L3-M02 vector migration namespace (schema ``layer3_vector`` only)."""

from __future__ import annotations

from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    LAYER3_VECTOR_SCHEMA,
    VERSION_TABLE,
    metadata,
)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = metadata


def _database_url() -> str:
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return configured_url
    return EnvironmentConfiguration().vector_database_url().render_as_string(hide_password=False)


def _include_object(
    obj: Any, name: str | None, type_: str, reflected: bool, compare_to: Any
) -> bool:
    """Only ``layer3_vector`` objects are ever compared or emitted."""
    schema = (
        getattr(obj, "schema", None)
        if type_ == "table"
        else getattr(getattr(obj, "table", None), "schema", None)
    )
    return schema in {None, LAYER3_VECTOR_SCHEMA}


def _context_options() -> dict[str, Any]:
    return {
        "target_metadata": target_metadata,
        "include_schemas": False,
        "include_object": _include_object,
        "version_table": VERSION_TABLE,
        "version_table_schema": LAYER3_VECTOR_SCHEMA,
        "compare_type": True,
    }


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **_context_options(),
    )
    context.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER3_VECTOR_SCHEMA}")
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {LAYER3_VECTOR_SCHEMA}"))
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
