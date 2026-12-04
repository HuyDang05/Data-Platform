"""Independent L3-M04 catalog migration namespace."""

from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import Base

LAYER3_SCHEMA = "layer3_catalog"
VERSION_TABLE = "alembic_version_l3_m04"
config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def _database_url() -> str:
    configured = config.get_main_option("sqlalchemy.url")
    return configured or EnvironmentConfiguration().catalog_database_url().render_as_string(
        hide_password=False
    )


def _options() -> dict[str, Any]:
    return {
        "target_metadata": target_metadata,
        "include_schemas": True,
        "version_table": VERSION_TABLE,
        "version_table_schema": LAYER3_SCHEMA,
        "compare_type": True,
    }


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(), literal_binds=True, dialect_opts={"paramstyle": "named"}, **_options()
    )
    context.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER3_SCHEMA}")
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {LAYER3_SCHEMA}"))
    connection.commit()
    context.configure(connection=connection, **_options())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    provided = config.attributes.get("connection")
    if isinstance(provided, Connection):
        _run(provided)
        return
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = _database_url()
    engine = engine_from_config(
        section, prefix="sqlalchemy.", poolclass=pool.NullPool, future=True, hide_parameters=True
    )
    with engine.connect() as connection:
        _run(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
