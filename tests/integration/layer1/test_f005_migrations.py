"""F005 migration-chain, classify_asset operation check, and M07 tables."""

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
    ClassificationRunModel,
    OperationRunModel,
    SemanticClaimModel,
)

F005_TABLES = {
    "classification_runs",
    "rule_signals",
    "glossary_candidates",
    "semantic_claims",
    "evidence_links",
    "conflict_reports",
    "safety_decisions",
    "annotation_proposals",
}


def _config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


@pytest.mark.integration
def test_f005_is_single_head_and_orm_exposes_m07_and_classify_asset() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f005_0005"]
    assert scripts.get_revision("f004_0004") is not None
    names = {table.partition(".")[2] for table in Base.metadata.tables}
    assert names >= F005_TABLES
    assert all(
        Base.metadata.tables[f"{LAYER1_SCHEMA}.{name}"].schema == LAYER1_SCHEMA
        for name in F005_TABLES
    )

    check_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in OperationRunModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "classify_asset" in check_sql
    runs = cast(Table, ClassificationRunModel.__table__)
    assert runs.c.tenant_id.nullable is False
    assert runs.c.input_fingerprint.nullable is False
    claims = cast(Table, SemanticClaimModel.__table__)
    claim_sql = " ".join(
        getattr(constraint.sqltext, "text", str(constraint.sqltext))
        for constraint in SemanticClaimModel.__table__.constraints
        if type(constraint).__name__ == "CheckConstraint"
    )
    assert "IN ('UNVERIFIED','PROPOSED','BLOCKED')" in claim_sql
    assert "'VERIFIED'" not in claim_sql.replace("'UNVERIFIED'", "")
    assert "tenant_id" in claims.c


@pytest.mark.integration
def test_f005_offline_upgrade_is_expand_only() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f004_0004:f005_0005", sql=True)

    sql = output.getvalue()
    assert "classify_asset" in sql
    assert "classification_runs" in sql
    assert "semantic_claims" in sql
    assert "annotation_proposals" in sql
    assert "DROP TABLE layer1_catalog.registered_sources" not in sql
    assert "DROP TABLE layer1_catalog.data_assets" not in sql
    assert "DROP TABLE layer1_catalog.document_indexes" not in sql


@pytest.mark.integration
def test_f005_offline_downgrade_guards_classify_asset_rows() -> None:
    output = StringIO()

    command.downgrade(_config(output_buffer=output), "f005_0005:f004_0004", sql=True)

    sql = output.getvalue()
    assert "remove F005 semantic-classification rows before downgrade" in sql
    assert "classify_asset" in sql
