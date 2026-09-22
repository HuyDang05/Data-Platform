"""F003 migration-chain and ORM compatibility tests."""

from __future__ import annotations

from io import StringIO
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Table

from data_platform.layer1.infrastructure.db.models import (
    AssetIssueModel,
    DataAssetModel,
    MetadataVersionModel,
    OperationRunModel,
    SourceConfigurationModel,
)


def _config(*, output_buffer: StringIO | None = None) -> Config:
    config = Config("alembic-layer1.ini", output_buffer=output_buffer)
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://migration_test:synthetic@127.0.0.1/layer1_test",
    )
    return config


@pytest.mark.integration
def test_f003_is_single_head_and_orm_exposes_shared_capability_columns() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f006_0006"]
    assert cast(Table, SourceConfigurationModel.__table__).c.credential_ref.nullable is True
    assets = cast(Table, DataAssetModel.__table__)
    assert assets.c.consecutive_missing_count.nullable is False
    assert assets.c.current_tool_risk.nullable is True
    assert assets.c.current_execution_policy.nullable is True
    assert cast(Table, MetadataVersionModel.__table__).c.fingerprint_algorithm.nullable is False
    issues = cast(Table, AssetIssueModel.__table__)
    assert issues.c.subject_kind.nullable is False
    assert issues.c.subject_reference.nullable is False
    assert issues.c.subject_fingerprint.nullable is False
    state_type = cast(Table, OperationRunModel.__table__).c.state.type
    assert int(getattr(state_type, "length", 0)) >= 24


@pytest.mark.integration
def test_f003_offline_upgrade_is_expand_only_and_backfills_before_constraints() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f002_0002:f003_0003", sql=True)

    sql = output.getvalue()
    assert "REST_API" in sql and "MCP" in sql
    assert "API_OPERATION" in sql and "MCP_RESOURCE" in sql and "MCP_TOOL" in sql
    assert "PARTIAL_SUCCESS".lower() in sql.lower()
    assert "consecutive_missing_count" in sql
    assert sql.index("UPDATE layer1_catalog.asset_issues") < sql.index(
        "ALTER TABLE layer1_catalog.asset_issues ALTER COLUMN subject_kind SET NOT NULL"
    )
    assert "DROP TABLE layer1_catalog.registered_sources" not in sql
    assert "DROP TABLE layer1_catalog.metadata_versions" not in sql


@pytest.mark.integration
def test_f003_offline_downgrade_guards_capability_rows() -> None:
    output = StringIO()

    command.downgrade(_config(output_buffer=output), "f003_0003:f002_0002", sql=True)

    sql = output.getvalue()
    assert "remove F003 REST/MCP rows before downgrade" in sql
    assert "source_type IN ('REST_API','MCP')" in sql
