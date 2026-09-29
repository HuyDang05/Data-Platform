"""F008 Layer 2 migration namespace is independent of Layer 1."""

from __future__ import annotations

from io import StringIO

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from data_platform.layer2.infrastructure.db.base import LAYER2_SCHEMA, Base
from data_platform.layer2.infrastructure.db.models import ProcessingRunModel

F008_TABLES = {
    "processing_runs",
    "inbox_events",
    "workflow_snapshots",
    "step_runs",
    "outbox_commands",
}


def _layer1_config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


def _layer2_config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer2.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer2_test",
    )
    return config


@pytest.mark.integration
def test_f008_is_single_layer2_head_and_orm_exposes_intake_tables() -> None:
    layer1 = ScriptDirectory.from_config(_layer1_config())
    layer2 = ScriptDirectory.from_config(_layer2_config())

    assert layer1.get_heads() == ["f007_0007"]
    assert layer2.get_heads() == ["f009_0002"]
    assert layer2.get_base() == "f008_0001"
    assert layer2.get_revision("f008_0001") is not None
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F008_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER2_SCHEMA}.{name}"].schema == LAYER2_SCHEMA
        for name in F008_TABLES
    )
    status_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in ProcessingRunModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "RUNNING" in status_sql
    assert "QUEUED" in status_sql


@pytest.mark.integration
def test_f008_offline_upgrade_is_expand_only_and_repeatable() -> None:
    first = StringIO()
    second = StringIO()
    config = _layer2_config(output_buffer=first)
    command.upgrade(config, "f008_0001", sql=True)
    command.upgrade(_layer2_config(output_buffer=second), "f008_0001", sql=True)

    sql = first.getvalue()
    assert "CREATE SCHEMA" in sql
    assert "processing_runs" in sql
    assert "inbox_events" in sql
    assert "alembic_version_layer2" in sql
    assert "alembic_version_layer1" not in sql
    assert "f007_0007" not in sql
    assert "DROP TABLE layer1_catalog.processing_plans" not in sql
    assert "CREATE SCHEMA" in second.getvalue()


@pytest.mark.integration
def test_f008_offline_downgrade_guards_existing_rows() -> None:
    output = StringIO()

    command.downgrade(_layer2_config(output_buffer=output), "f008_0001:base", sql=True)

    sql = output.getvalue()
    assert "remove F008 layer2-intake rows before downgrade" in sql
