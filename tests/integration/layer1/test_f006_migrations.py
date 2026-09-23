"""F006 migration-chain, M08 tables, and guarded downgrade."""

from __future__ import annotations

from io import StringIO
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Table

from data_platform.layer1.infrastructure.db.base import LAYER1_SCHEMA, Base
from data_platform.layer1.infrastructure.db.models import ReviewTaskModel

F006_TABLES = {
    "review_tasks",
    "review_assignments",
    "review_decisions",
    "review_votes",
    "field_corrections",
    "verified_annotations",
    "review_outbox_events",
    "publish_eligibility",
    "feedback_records",
    "reverification_links",
}


def _config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


@pytest.mark.integration
def test_f006_is_single_head_and_orm_exposes_m08_tables() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f007_0007"]
    assert scripts.get_revision("f005_0005") is not None
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F006_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER1_SCHEMA}.{name}"].schema == LAYER1_SCHEMA
        for name in F006_TABLES
    )
    tasks = cast(Table, ReviewTaskModel.__table__)
    assert tasks.c.tenant_id.nullable is False
    assert tasks.c.version.nullable is False
    assert tasks.c.input_fingerprint.nullable is False
    status_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in ReviewTaskModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "PENDING" in status_sql
    assert "REASSIGNED" not in status_sql


@pytest.mark.integration
def test_f006_offline_upgrade_is_expand_only() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f005_0005:f006_0006", sql=True)

    sql = output.getvalue()
    assert "review_tasks" in sql
    assert "verified_annotations" in sql
    assert "review_outbox_events" in sql
    assert "publish_eligibility" in sql
    assert "DROP TABLE layer1_catalog.annotation_proposals" not in sql
    assert "DROP TABLE layer1_catalog.classification_runs" not in sql


@pytest.mark.integration
def test_f006_offline_downgrade_guards_review_rows() -> None:
    output = StringIO()

    command.downgrade(_config(output_buffer=output), "f006_0006:f005_0005", sql=True)

    sql = output.getvalue()
    assert "remove F006 hitl-review rows before downgrade" in sql
