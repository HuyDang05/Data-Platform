"""F004 migration-chain, operation-type, M06 tables, and FTS evidence."""

from __future__ import annotations

from io import StringIO
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Table

from data_platform.layer1.infrastructure.db.base import LAYER1_SCHEMA, Base
from data_platform.layer1.infrastructure.db.models import (
    DocumentChunkModel,
    DocumentIndexModel,
    OperationRunModel,
)

F004_TABLES = {
    "document_indexes",
    "document_versions",
    "parsed_blocks",
    "document_chunks",
    "index_snapshots",
    "retrieval_runs",
    "context_packages",
}


def _config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


@pytest.mark.integration
def test_f004_is_single_head_and_orm_exposes_m06_and_index_document() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f006_0006"]
    assert scripts.get_revision("f004_0004") is not None
    assert scripts.get_revision("f003_0003") is not None
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F004_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER1_SCHEMA}.{name}"].schema == LAYER1_SCHEMA
        for name in F004_TABLES
    )

    check_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in OperationRunModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "index_document" in check_sql
    chunks = cast(Table, DocumentChunkModel.__table__)
    assert "search_vector" in chunks.c
    indexes = {index.name for index in chunks.indexes}
    assert "ix_document_chunks_search_vector" in indexes
    document_index = cast(Table, DocumentIndexModel.__table__)
    assert document_index.c.tenant_id.nullable is False


@pytest.mark.integration
def test_f004_offline_upgrade_is_expand_only_and_adds_fts() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f003_0003:f004_0004", sql=True)

    sql = output.getvalue()
    assert "index_document" in sql
    assert "document_indexes" in sql
    assert "document_chunks" in sql
    assert "tsvector" in sql.lower()
    assert "USING gin" in sql or "using gin" in sql.lower()
    assert "DROP TABLE layer1_catalog.registered_sources" not in sql
    assert "DROP TABLE layer1_catalog.data_assets" not in sql


@pytest.mark.integration
def test_f004_offline_downgrade_guards_index_document_rows() -> None:
    output = StringIO()

    command.downgrade(_config(output_buffer=output), "f004_0004:f003_0003", sql=True)

    sql = output.getvalue()
    assert "remove F004 documentation-context rows before downgrade" in sql
    assert "index_document" in sql
