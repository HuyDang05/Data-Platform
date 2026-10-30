from importlib import import_module
from unittest.mock import MagicMock

import pytest
import sqlalchemy as sa


def test_runtime_payload_migration_skips_columns_already_created_by_current_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    revision = import_module("migrations.layer2.versions.l2r_0001_runtime_payloads")
    add_column = MagicMock()
    monkeypatch.setattr(revision, "_columns", lambda inspector, table: {"domain_payload"})
    monkeypatch.setattr(revision.op, "get_bind", lambda: object())
    monkeypatch.setattr(revision.sa, "inspect", lambda bind: object())
    monkeypatch.setattr(revision.op, "get_bind", lambda: object())
    monkeypatch.setattr(revision.sa, "inspect", lambda bind: object())
    monkeypatch.setattr(revision.op, "add_column", add_column)

    revision._add_column_if_missing(
        "m01_processing_runs", sa.Column("domain_payload", sa.LargeBinary())
    )

    add_column.assert_not_called()


def test_runtime_payload_migration_adds_column_for_older_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    revision = import_module("migrations.layer2.versions.l2r_0001_runtime_payloads")
    add_column = MagicMock()
    monkeypatch.setattr(revision, "_columns", lambda inspector, table: set())
    monkeypatch.setattr(revision.op, "get_bind", lambda: object())
    monkeypatch.setattr(revision.sa, "inspect", lambda bind: object())
    monkeypatch.setattr(revision.op, "add_column", add_column)

    column = sa.Column("domain_payload", sa.LargeBinary())
    revision._add_column_if_missing("m01_processing_runs", column)

    add_column.assert_called_once_with(
        "m01_processing_runs", column, schema="layer2_processing"
    )
