"""F009 Layer 2 migration revises f008_0001 without editing that file."""

from __future__ import annotations

from io import StringIO

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from data_platform.layer2.infrastructure.db.base import LAYER2_SCHEMA, Base
from data_platform.layer2.infrastructure.db.models import ProcessingRunModel

F009_TABLES = {
    "step_attempts",
    "batch_checkpoints",
    "access_attempts",
    "artifact_manifests",
    "extracted_batch_manifests",
    "quality_reports",
    "outbox_events",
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
def test_f009_is_layer2_head_revising_f008() -> None:
    layer1 = ScriptDirectory.from_config(_layer1_config())
    layer2 = ScriptDirectory.from_config(_layer2_config())

    assert layer1.get_heads() == ["f007_0007"]
    assert layer2.get_heads() == ["f009_0002"]
    assert layer2.get_base() == "f008_0001"
    revision = layer2.get_revision("f009_0002")
    assert revision.down_revision == "f008_0001"
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F009_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER2_SCHEMA}.{name}"].schema == LAYER2_SCHEMA
        for name in F009_TABLES
    )
    status_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in ProcessingRunModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "QUEUED" in status_sql
    assert "RUNNING" in status_sql
    assert "READY_FOR_ENTITY_RESOLUTION" in status_sql
    assert "status <> 'RUNNING'" not in status_sql
    assert "SUCCEEDED" not in status_sql


@pytest.mark.integration
def test_f009_offline_upgrade_from_f008_is_repeatable() -> None:
    first = StringIO()
    second = StringIO()
    command.upgrade(_layer2_config(output_buffer=first), "f009_0002", sql=True)
    command.upgrade(_layer2_config(output_buffer=second), "f009_0002", sql=True)

    sql = first.getvalue()
    assert "ck_processing_runs_no_running" in sql
    assert "artifact_manifests" in sql
    assert "outbox_events" in sql
    assert "alembic_version_layer1" not in sql
    assert "f007_0007" not in sql
    assert "CREATE SCHEMA" in second.getvalue() or "artifact_manifests" in second.getvalue()


@pytest.mark.integration
def test_f009_offline_downgrade_guards_structured_rows() -> None:
    output = StringIO()
    command.downgrade(_layer2_config(output_buffer=output), "f009_0002:f008_0001", sql=True)
    sql = output.getvalue()
    assert "remove F009 structured-processing rows before downgrade" in sql
