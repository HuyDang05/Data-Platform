"""F002 migration-chain and schema compatibility tests."""

from __future__ import annotations

from io import StringIO
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import CheckConstraint, Table

from data_platform.layer1.infrastructure.db.base import LAYER1_SCHEMA, Base
from data_platform.layer1.infrastructure.db.models import (
    AssetIssueModel,
    DataAssetModel,
    SourceConfigurationModel,
)

EXPECTED_TABLES = {
    "annotation_proposals",
    "asset_issues",
    "classification_runs",
    "conflict_reports",
    "context_packages",
    "data_assets",
    "discovery_scopes",
    "document_chunks",
    "document_indexes",
    "document_versions",
    "evidence_links",
    "glossary_candidates",
    "index_snapshots",
    "metadata_versions",
    "operation_requests",
    "operation_runs",
    "parsed_blocks",
    "registered_sources",
    "retrieval_runs",
    "rule_signals",
    "safety_decisions",
    "semantic_claims",
    "source_configurations",
    "feedback_records",
    "field_corrections",
    "publish_eligibility",
    "review_assignments",
    "review_decisions",
    "review_outbox_events",
    "review_tasks",
    "review_votes",
    "verified_annotations",
    "reverification_links",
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
def test_f002_is_the_single_layer1_head_and_orm_matches_expanded_schema() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f007_0007"]
    assert scripts.get_revision("f002_0002") is not None
    assert scripts.get_base() == "f001_0001"
    assert set(Base.metadata.tables) == {f"{LAYER1_SCHEMA}.{name}" for name in EXPECTED_TABLES}

    configuration = cast(Table, SourceConfigurationModel.__table__)
    assert configuration.c.configuration_kind.nullable is False
    assert configuration.c.host.nullable is True
    assert configuration.c.configuration_payload.nullable is True
    assert any(
        isinstance(constraint, CheckConstraint)
        and constraint.name == "ck_source_configurations_kind_payload"
        for constraint in configuration.constraints
    )

    assets = cast(Table, DataAssetModel.__table__)
    assert assets.c.current_validation_status.nullable is True
    assert assets.c.observation_status_run_id.nullable is False
    assert assets.c.observation_status_changed_at.nullable is False
    assert cast(Table, AssetIssueModel.__table__).schema == LAYER1_SCHEMA


@pytest.mark.integration
def test_f002_offline_delta_backfills_discriminators_before_enforcing_constraints() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "f001_0001:f002_0002", sql=True)

    sql = output.getvalue()
    configuration_backfill = sql.index(
        "UPDATE layer1_catalog.source_configurations SET configuration_kind = 'POSTGRESQL'"
    )
    configuration_not_null = sql.index(
        "ALTER TABLE layer1_catalog.source_configurations "
        "ALTER COLUMN configuration_kind SET NOT NULL"
    )
    scope_backfill = sql.index(
        "UPDATE layer1_catalog.discovery_scopes SET scope_kind = 'RELATIONAL'"
    )
    scope_not_null = sql.index(
        "ALTER TABLE layer1_catalog.discovery_scopes ALTER COLUMN scope_kind SET NOT NULL"
    )

    assert configuration_backfill < configuration_not_null
    assert scope_backfill < scope_not_null
    assert "CREATE TABLE layer1_catalog.asset_issues" in sql
    assert "PDF_COLLECTION" in sql
    assert "PDF_DOCUMENT" in sql
    assert "DROP TABLE layer1_catalog.registered_sources" not in sql
    assert "DROP TABLE layer1_catalog.metadata_versions" not in sql
