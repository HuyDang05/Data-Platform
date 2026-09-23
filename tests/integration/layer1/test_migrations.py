"""Layer 1 migration head, ownership, and repeatable-upgrade checks."""

from __future__ import annotations

import os
import socket
from io import StringIO
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from scripts.dev import ProfileConfig, collect_doctor_report, prepare_environment
from sqlalchemy import ForeignKeyConstraint, Table

from data_platform.layer1.infrastructure.db.base import LAYER1_SCHEMA, Base
from data_platform.layer1.infrastructure.db.models import OperationRunModel
from integration.smoke_support import service_database_lines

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
    "catalog_projections",
    "catalog_references",
    "processing_plans",
    "publication_attempts",
    "publication_outbox_events",
    "publications",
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
def test_layer1_metadata_and_migration_expose_one_independent_head() -> None:
    scripts = ScriptDirectory.from_config(_config())

    assert scripts.get_heads() == ["f007_0007"]
    assert scripts.get_base() == "f001_0001"
    assert set(Base.metadata.tables) == {f"{LAYER1_SCHEMA}.{table}" for table in EXPECTED_TABLES}
    assert all(table.schema == LAYER1_SCHEMA for table in Base.metadata.tables.values())

    for table in Base.metadata.tables.values():
        for constraint in table.constraints:
            if isinstance(constraint, ForeignKeyConstraint):
                assert "tenant_id" in constraint.column_keys

    operation_runs = cast(Table, OperationRunModel.__table__)
    active_index = next(
        index for index in operation_runs.indexes if index.name == "uq_operation_runs_active"
    )
    assert active_index.unique is True
    assert active_index.dialect_options["postgresql"]["where"] is not None


@pytest.mark.integration
def test_offline_upgrade_targets_only_layer1_operational_schema() -> None:
    output = StringIO()

    command.upgrade(_config(output_buffer=output), "head", sql=True)

    sql = output.getvalue()
    assert "alembic_version_layer1" in sql
    assert "layer1_catalog" in sql
    assert all(table in sql for table in EXPECTED_TABLES)
    assert "platform_core" not in sql
    assert "alembic_version_foundation" not in sql
    assert "crm_" not in sql.lower()


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_repeated_upgrade_reaches_layer1_head_without_touching_crm() -> None:
    config = ProfileConfig.for_profile(
        "test", run_id=str(uuid4()), api_port=_free_port(), project_root=Path.cwd()
    )
    try:
        prepare_environment(config, report=collect_doctor_report(config))
        crm_before = service_database_lines(
            config,
            "crm-db",
            config.crm_database,
            config.crm_user,
            "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
        )
        for _ in range(2):
            config.orchestrator._run(
                "run",
                "--rm",
                "--no-deps",
                "--entrypoint",
                "alembic",
                "api",
                "-c",
                "alembic-layer1.ini",
                "upgrade",
                "head",
                timeout_seconds=90,
            )
        assert service_database_lines(
            config,
            "operational-db",
            config.operational_database,
            config.operational_user,
            "SELECT version_num FROM public.alembic_version_layer1",
        ) == ["f007_0007"]
        assert (
            set(
                service_database_lines(
                    config,
                    "operational-db",
                    config.operational_database,
                    config.operational_user,
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='layer1_catalog' ORDER BY table_name",
                )
            )
            == EXPECTED_TABLES
        )
        assert (
            service_database_lines(
                config,
                "crm-db",
                config.crm_database,
                config.crm_user,
                "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
            )
            == crm_before
        )
        assert LAYER1_SCHEMA not in crm_before
    finally:
        config.orchestrator.destroy_test_resources()
