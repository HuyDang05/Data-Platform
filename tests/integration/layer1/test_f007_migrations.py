"""F007 migration-chain, M09 tables, and guarded downgrade."""

from __future__ import annotations

from io import StringIO
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Table

from data_platform.layer1.infrastructure.db.base import LAYER1_SCHEMA, Base
from data_platform.layer1.infrastructure.db.models import PublicationModel

F007_TABLES = {
    "publications",
    "publication_attempts",
    "catalog_projections",
    "catalog_references",
    "processing_plans",
    "publication_outbox_events",
    "reconciliation_reports",
}


def _config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


@pytest.mark.integration
def test_f007_is_single_head_and_orm_exposes_m09_tables() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f007_0007"]
    assert scripts.get_revision("f006_0006") is not None
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F007_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER1_SCHEMA}.{name}"].schema == LAYER1_SCHEMA
        for name in F007_TABLES
    )
    publications = cast(Table, PublicationModel.__table__)
    assert publications.c.tenant_id.nullable is False
    assert publications.c.asset_version.nullable is False
    status_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in PublicationModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "PENDING" in status_sql
    assert "SUCCEEDED" in status_sql
    assert "CONFLICT" in status_sql


@pytest.mark.integration
def test_f007_offline_upgrade_is_expand_only() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f006_0006:f007_0007", sql=True)

    sql = output.getvalue()
    assert "publications" in sql
    assert "processing_plans" in sql
    assert "publication_outbox_events" in sql
    assert "DROP TABLE layer1_catalog.review_tasks" not in sql
    assert "DROP TABLE layer1_catalog.verified_annotations" not in sql


@pytest.mark.integration
def test_f007_offline_downgrade_guards_publication_rows() -> None:
    output = StringIO()

    command.downgrade(_config(output_buffer=output), "f007_0007:f006_0006", sql=True)

    sql = output.getvalue()
    assert "remove F007 catalog-publication rows before downgrade" in sql
