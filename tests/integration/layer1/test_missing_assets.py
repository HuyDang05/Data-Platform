"""US8 complete-run missing asset and reactivation coverage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalAssetCandidate,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ObservationStatus,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    canonicalize_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import RegisteredSource
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.models import (
    DataAssetModel,
    MetadataVersionModel,
    RegisteredSourceModel,
)
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 14, 11, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _run(run_id: UUID, offset: int, *, scope_version: int = 1) -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=scope_version,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW + timedelta(seconds=offset),
        deadline_at=NOW + timedelta(seconds=offset + 120),
        run_id=run_id,
    ).start(execution_token=run_id, now=NOW + timedelta(seconds=offset + 1))


def _scope(*, version: int, object_pattern: str) -> DiscoveryScope:
    return DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=version,
        rules=(
            ScopeRule(
                effect=ScopeEffect.ALLOW,
                schema_pattern="public",
                object_pattern=object_pattern,
                object_types=(ObjectType.TABLE,),
            ),
        ),
        created_by="tester",
        created_at=NOW,
    )


def _candidate() -> CanonicalAssetCandidate:
    observation = TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "customer"),
        asset_type=AssetType.TABLE,
        object_comment=None,
        fields=(
            TechnicalFieldObservation(
                name="id",
                ordinal_position=1,
                source_datatype="bigint",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                nullable=False,
                primary_key_ordinal=1,
            ),
        ),
        relationships=(),
    )
    return canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation,))[0]


def _initial_rows(
    source_row: RegisteredSourceModel,
    candidate: CanonicalAssetCandidate,
) -> tuple[DataAssetModel, MetadataVersionModel]:
    first_id = UUID("22222222-2222-4222-8222-222222222222")
    run = _run(first_id, 0)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run), source_row]
    session.scalars.return_value = ()
    SqlCatalogUnitOfWork(cast(Session, session)).publish_discovery(
        run.tenant_id,
        run.id,
        execution_token=run.id,
        expected_row_version=run.row_version,
        candidates=(candidate,),
        now=NOW + timedelta(seconds=2),
    )
    return (
        next(iter(session.add_all.call_args_list[0].args[0])),
        next(iter(session.add_all.call_args_list[1].args[0])),
    )


@pytest.mark.integration
def test_complete_same_scope_marks_missing_then_observation_reactivates_without_new_version() -> (
    None
):
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    source_row = mapping._source_model(source)
    candidate = _candidate()
    asset_row, version_row = _initial_rows(source_row, candidate)
    version_id = asset_row.current_metadata_version_id

    missing_id = UUID("44444444-4444-4444-8444-444444444444")
    missing_run = _run(missing_id, 10)
    missing_session = MagicMock()
    missing_session.scalar.side_effect = [
        mapping._run_model(missing_run),
        source_row,
        mapping._scope_model(_scope(version=1, object_pattern="*")),
    ]
    missing_session.scalars.return_value = (asset_row,)
    missing_terminal = SqlCatalogUnitOfWork(cast(Session, missing_session)).publish_discovery(
        missing_run.tenant_id,
        missing_run.id,
        execution_token=missing_run.id,
        expected_row_version=missing_run.row_version,
        candidates=(),
        now=NOW + timedelta(seconds=12),
    )

    assert missing_terminal is not None and missing_terminal.result_summary == {
        "asset_count": 0,
        "changed_count": 0,
        "unchanged_count": 0,
        "not_observed_count": 1,
    }
    assert asset_row.observation_status == ObservationStatus.NOT_OBSERVED.value
    assert asset_row.current_metadata_version_id == version_id
    assert asset_row.current_version_number == 1
    assert asset_row.last_observed_run_id != missing_run.id
    assert version_row.creating_run_id != missing_run.id
    missing_session.add_all.assert_not_called()

    observed_id = UUID("55555555-5555-4555-8555-555555555555")
    observed_run = _run(observed_id, 20)
    observed_session = MagicMock()
    observed_session.scalar.side_effect = [mapping._run_model(observed_run), source_row]
    observed_session.scalars.return_value = (asset_row,)
    observed_terminal = SqlCatalogUnitOfWork(cast(Session, observed_session)).publish_discovery(
        observed_run.tenant_id,
        observed_run.id,
        execution_token=observed_run.id,
        expected_row_version=observed_run.row_version,
        candidates=(candidate,),
        now=NOW + timedelta(seconds=22),
    )

    assert observed_terminal is not None and observed_terminal.result_summary == {
        "asset_count": 1,
        "changed_count": 0,
        "unchanged_count": 1,
        "not_observed_count": 0,
    }
    assert asset_row.observation_status == ObservationStatus.ACTIVE.value
    assert asset_row.current_metadata_version_id == version_id
    assert asset_row.last_observed_run_id == observed_run.id
    observed_session.add_all.assert_not_called()


@pytest.mark.integration
def test_scope_excluded_and_failed_runs_preserve_asset_status_and_history() -> None:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    source_row = mapping._source_model(source)
    asset_row, version_row = _initial_rows(source_row, _candidate())
    original = (
        asset_row.observation_status,
        asset_row.current_metadata_version_id,
        asset_row.current_version_number,
        asset_row.last_observed_run_id,
        asset_row.row_version,
        version_row.creating_run_id,
    )

    excluded_id = UUID("66666666-6666-4666-8666-666666666666")
    excluded_run = _run(excluded_id, 30, scope_version=2)
    excluded_session = MagicMock()
    excluded_session.scalar.side_effect = [
        mapping._run_model(excluded_run),
        source_row,
        mapping._scope_model(_scope(version=2, object_pattern="orders*")),
    ]
    excluded_session.scalars.return_value = (asset_row,)
    excluded_terminal = SqlCatalogUnitOfWork(cast(Session, excluded_session)).publish_discovery(
        excluded_run.tenant_id,
        excluded_run.id,
        execution_token=excluded_run.id,
        expected_row_version=excluded_run.row_version,
        candidates=(),
        now=NOW + timedelta(seconds=32),
    )

    assert excluded_terminal is not None and excluded_terminal.result_summary is not None
    assert excluded_terminal.result_summary["not_observed_count"] == 0
    assert (
        asset_row.observation_status,
        asset_row.current_metadata_version_id,
        asset_row.current_version_number,
        asset_row.last_observed_run_id,
        asset_row.row_version,
        version_row.creating_run_id,
    ) == original

    failed_id = UUID("77777777-7777-4777-8777-777777777777")
    failed_run = _run(failed_id, 40)
    failed_session = MagicMock()
    failed_session.scalar.return_value = mapping._run_model(failed_run)
    completed = SqlCatalogUnitOfWork(cast(Session, failed_session)).complete_discovery_failure(
        failed_run.tenant_id,
        failed_run.id,
        execution_token=failed_run.id,
        expected_row_version=failed_run.row_version,
        code="DEPENDENCY_UNAVAILABLE",
        message="Catalog collection failed",
        retryable=False,
        now=NOW + timedelta(seconds=42),
    )

    assert completed is True
    assert failed_session.scalar.return_value.state == OperationState.FAILED.value
    assert (
        asset_row.observation_status,
        asset_row.current_metadata_version_id,
        asset_row.current_version_number,
        asset_row.last_observed_run_id,
        asset_row.row_version,
        version_row.creating_run_id,
    ) == original
    failed_session.scalars.assert_not_called()
