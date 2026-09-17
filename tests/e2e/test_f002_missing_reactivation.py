"""Vertical Phase 8 PDF disappearance and reactivation lifecycle."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.contracts.v2.assets import FileIdentityV2, asset_summary_v2
from data_platform.layer1.domain.metadata import ObservationStatus
from data_platform.layer1.domain.operation import OperationState
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from integration.layer1.test_f002_missing_reactivation import (
    NOW,
    _candidate,
    _catalog_rows,
    _run,
    _scope,
    _snapshot,
    _source,
)

FIXTURE = Path("infra/fixtures/pdf/lifecycle-scenarios.json")


@pytest.mark.e2e
def test_disappearance_missing_reactivation_and_false_missing_guards_match_fixture() -> None:
    fixture = cast(dict[str, Any], json.loads(FIXTURE.read_text(encoding="utf-8")))
    expectations = {item["name"]: item["expected"] for item in fixture["scenarios"]}
    asset_row, _ = _catalog_rows()
    asset_id = asset_row.id
    version_id = asset_row.current_metadata_version_id
    original_last_observed = asset_row.last_observed_at

    excluded_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    excluded_run = _run(excluded_id, scope_version=2)
    excluded_session = MagicMock()
    excluded_session.scalar.side_effect = [
        mapping._run_model(excluded_run),
        mapping._source_model(_source()),
        mapping._scope_model(_scope(2, deny_reports=True)),
    ]
    excluded_session.scalars.return_value = (asset_row,)
    excluded = SqlCatalogUnitOfWork(cast(Session, excluded_session)).publish_file_discovery(
        "tenant-a",
        excluded_id,
        execution_token=excluded_id,
        expected_row_version=excluded_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=2), scope_version=2),
        now=NOW + timedelta(minutes=2),
    )
    scope_expected = expectations["scope-change-excludes-path"]
    assert excluded is not None and excluded.result_summary is not None
    assert excluded.result_summary["missing_count"] == scope_expected["missing_count"]
    assert asset_row.observation_status == scope_expected["observation_status"]

    failed_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
    failed_run = _run(failed_id)
    failed_session = MagicMock()
    failed_session.scalar.return_value = mapping._run_model(failed_run)
    assert SqlCatalogUnitOfWork(cast(Session, failed_session)).complete_discovery_failure(
        "tenant-a",
        failed_id,
        execution_token=failed_id,
        expected_row_version=failed_run.row_version,
        code="METADATA_COLLECTION_ERROR",
        message="Collection scan incomplete",
        retryable=False,
        now=NOW + timedelta(minutes=3),
    )
    assert failed_session.scalar.return_value.state == OperationState.FAILED.value
    assert asset_row.observation_status == expectations["failed-or-incomplete-scan"][
        "observation_status"
    ]

    missing_id = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
    missing_run = _run(missing_id)
    missing_session = MagicMock()
    missing_session.scalar.side_effect = [
        mapping._run_model(missing_run),
        mapping._source_model(_source()),
        mapping._scope_model(_scope()),
    ]
    missing_session.scalars.return_value = (asset_row,)
    missing = SqlCatalogUnitOfWork(cast(Session, missing_session)).publish_file_discovery(
        "tenant-a",
        missing_id,
        execution_token=missing_id,
        expected_row_version=missing_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=4)),
        now=NOW + timedelta(minutes=4),
    )
    missing_expected = expectations["remove-after-complete-same-scope-scan"]
    assert missing is not None and missing.result_summary is not None
    assert missing.result_summary["missing_count"] == missing_expected["missing_count"]
    assert asset_row.observation_status == missing_expected["observation_status"]
    assert asset_row.id == asset_id
    assert asset_row.current_metadata_version_id == version_id
    assert asset_row.last_observed_at == original_last_observed

    restored_id = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
    restored_run = _run(restored_id)
    restored_session = MagicMock()
    restored_session.scalar.side_effect = [
        mapping._run_model(restored_run),
        mapping._source_model(_source()),
    ]
    restored_session.scalars.return_value = (asset_row,)
    restored = SqlCatalogUnitOfWork(cast(Session, restored_session)).publish_file_discovery(
        "tenant-a",
        restored_id,
        execution_token=restored_id,
        expected_row_version=restored_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=5), _candidate()),
        now=NOW + timedelta(minutes=5),
    )
    restored_expected = expectations["restore-same-content"]
    summary = asset_summary_v2(mapping._asset_from_model(asset_row))
    assert restored is not None and restored.result_summary is not None
    assert restored.result_summary["reactivated_count"] == restored_expected[
        "reactivated_count"
    ]
    assert summary.asset_id == asset_id
    assert summary.observation_status == restored_expected["observation_status"]
    assert summary.last_observed_at == NOW + timedelta(minutes=5)
    assert summary.last_observed_run_id == restored_id
    assert cast(FileIdentityV2, summary.external_identity).relative_path == fixture[
        "identity_path"
    ]
    assert summary.observation_status == ObservationStatus.ACTIVE.value
