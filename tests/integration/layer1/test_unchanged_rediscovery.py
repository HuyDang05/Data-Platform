"""US7 two-run unchanged rediscovery integration coverage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.domain.metadata import (
    AssetType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    canonicalize_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
FIRST_RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
SECOND_RUN_ID = UUID("99999999-9999-4999-8999-999999999999")


def _run(run_id: UUID, offset: int) -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW + timedelta(seconds=offset),
        deadline_at=NOW + timedelta(seconds=offset + 120),
        run_id=run_id,
    ).start(execution_token=run_id, now=NOW + timedelta(seconds=offset + 1))


def _observations(*, shuffled: bool) -> tuple[TechnicalAssetObservation, ...]:
    identifier = TechnicalFieldObservation(
        name="id",
        ordinal_position=1,
        source_datatype="bigint",
        declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
        nullable=False,
        default_expression="generated on first run" if not shuffled else "changed default",
        comment="first comment" if not shuffled else "changed comment",
        primary_key_ordinal=1,
    )
    label = TechnicalFieldObservation(
        name="name",
        ordinal_position=2,
        source_datatype="text",
        declared_type_identity=DeclaredTypeIdentity("pg_catalog", "text", "S"),
        nullable=True,
    )
    customer = TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "customer"),
        asset_type=AssetType.TABLE,
        object_comment="first" if not shuffled else "second",
        fields=(label, identifier) if shuffled else (identifier, label),
        relationships=(),
    )
    view = TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "customer_view"),
        asset_type=AssetType.VIEW,
        object_comment=None,
        fields=(label,),
        relationships=(),
    )
    return (view, customer) if shuffled else (customer, view)


@pytest.mark.integration
def test_two_unchanged_runs_keep_assets_versions_and_refresh_run_provenance() -> None:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    first_candidates = canonicalize_observations(
        source.tenant_id, SOURCE_ID, _observations(shuffled=False)
    )
    second_candidates = canonicalize_observations(
        source.tenant_id, SOURCE_ID, _observations(shuffled=True)
    )
    assert [(item.asset_id, item.fingerprint) for item in first_candidates] == [
        (item.asset_id, item.fingerprint) for item in second_candidates
    ]

    first_run = _run(FIRST_RUN_ID, 0)
    source_row = mapping._source_model(source)
    first_session = MagicMock()
    first_session.scalar.side_effect = [mapping._run_model(first_run), source_row]
    first_session.scalars.return_value = ()
    first_unit = SqlCatalogUnitOfWork(cast(Session, first_session))
    first_terminal = first_unit.publish_discovery(
        source.tenant_id,
        first_run.id,
        execution_token=FIRST_RUN_ID,
        expected_row_version=first_run.row_version,
        candidates=first_candidates,
        now=NOW + timedelta(seconds=2),
    )
    asset_rows = tuple(first_session.add_all.call_args_list[0].args[0])
    version_rows = tuple(first_session.add_all.call_args_list[1].args[0])
    initial_version_ids = {row.id for row in version_rows}

    second_run = _run(SECOND_RUN_ID, 10)
    second_session = MagicMock()
    second_session.scalar.side_effect = [mapping._run_model(second_run), source_row]
    second_session.scalars.return_value = asset_rows
    second_unit = SqlCatalogUnitOfWork(cast(Session, second_session))
    second_terminal = second_unit.publish_discovery(
        source.tenant_id,
        second_run.id,
        execution_token=SECOND_RUN_ID,
        expected_row_version=second_run.row_version,
        candidates=tuple(reversed(second_candidates)),
        now=NOW + timedelta(seconds=12),
    )

    assert first_terminal is not None and first_terminal.state is OperationState.SUCCEEDED
    assert second_terminal is not None and second_terminal.state is OperationState.SUCCEEDED
    assert second_terminal.result_summary == {
        "asset_count": 2,
        "changed_count": 0,
        "unchanged_count": 2,
        "not_observed_count": 0,
    }
    second_session.add_all.assert_not_called()
    assert {row.creating_run_id for row in version_rows} == {FIRST_RUN_ID}
    assert {row.current_metadata_version_id for row in asset_rows} == initial_version_ids
    assert {row.current_version_number for row in asset_rows} == {1}
    assert {row.last_observed_run_id for row in asset_rows} == {SECOND_RUN_ID}
    assert {row.row_version for row in asset_rows} == {2}
    assert second_terminal.id == SECOND_RUN_ID
    assert source_row.latest_discovery_run_id == SECOND_RUN_ID
