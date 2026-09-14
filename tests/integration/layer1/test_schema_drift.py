"""US8 schema drift and A-to-B-to-A publication coverage."""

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
    ChangeType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    canonicalize_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.models import (
    DataAssetModel,
    MetadataVersionModel,
    RegisteredSourceModel,
)
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 14, 10, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_IDS = (
    UUID("22222222-2222-4222-8222-222222222222"),
    UUID("44444444-4444-4444-8444-444444444444"),
    UUID("55555555-5555-4555-8555-555555555555"),
)


def _run(index: int) -> OperationRun:
    run_id = RUN_IDS[index]
    offset = index * 10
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


def _candidate(*, loyalty_tier: bool) -> CanonicalAssetCandidate:
    fields = [
        TechnicalFieldObservation(
            name="id",
            ordinal_position=1,
            source_datatype="bigint",
            declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
            nullable=False,
            primary_key_ordinal=1,
        )
    ]
    if loyalty_tier:
        fields.append(
            TechnicalFieldObservation(
                name="loyalty_tier",
                ordinal_position=2,
                source_datatype="text",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "text", "S"),
                nullable=True,
            )
        )
    observation = TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "customer"),
        asset_type=AssetType.TABLE,
        object_comment=None,
        fields=tuple(fields),
        relationships=(),
    )
    return canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation,))[0]


def _publish_initial(
    source_row: RegisteredSourceModel,
    candidate: CanonicalAssetCandidate,
) -> tuple[OperationRun | None, DataAssetModel, MetadataVersionModel]:
    run = _run(0)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run), source_row]
    session.scalars.return_value = ()
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_discovery(
        run.tenant_id,
        run.id,
        execution_token=run.id,
        expected_row_version=run.row_version,
        candidates=(candidate,),
        now=NOW + timedelta(seconds=2),
    )
    return (
        terminal,
        next(iter(session.add_all.call_args_list[0].args[0])),
        next(iter(session.add_all.call_args_list[1].args[0])),
    )


@pytest.mark.integration
def test_schema_drift_creates_adjacent_versions_and_a_to_b_to_a_is_version_three() -> None:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    source_row = mapping._source_model(source)
    candidate_a = _candidate(loyalty_tier=False)
    candidate_b = _candidate(loyalty_tier=True)

    first_terminal, asset_row, version_one = _publish_initial(source_row, candidate_a)
    stable_asset_id = asset_row.id

    run_two = _run(1)
    second_session = MagicMock()
    second_session.scalar.side_effect = [
        mapping._run_model(run_two),
        source_row,
        version_one,
    ]
    second_session.scalars.return_value = (asset_row,)
    second_terminal = SqlCatalogUnitOfWork(cast(Session, second_session)).publish_discovery(
        run_two.tenant_id,
        run_two.id,
        execution_token=run_two.id,
        expected_row_version=run_two.row_version,
        candidates=(candidate_b,),
        now=NOW + timedelta(seconds=12),
    )
    version_two = next(iter(second_session.add_all.call_args.args[0]))

    assert first_terminal is not None and first_terminal.state is OperationState.SUCCEEDED
    assert second_terminal is not None and second_terminal.result_summary == {
        "asset_count": 1,
        "changed_count": 1,
        "unchanged_count": 0,
        "not_observed_count": 0,
    }
    assert asset_row.id == stable_asset_id == candidate_b.asset_id
    assert asset_row.current_version_number == 2
    assert asset_row.current_metadata_version_id == version_two.id
    assert asset_row.current_fingerprint == candidate_b.fingerprint
    assert version_two.version_number == 2
    assert version_two.predecessor_version_id == version_one.id
    assert version_two.creating_run_id == run_two.id
    assert version_two.structured_diff == [
        {
            "change_type": ChangeType.FIELD_ADDED.value,
            "subject": "field:loyalty_tier",
            "before": None,
            "after": {
                "name": "loyalty_tier",
                "ordinal_position": 2,
                "source_datatype": "text",
                "declared_type_identity": {
                    "schema_name": "pg_catalog",
                    "type_name": "text",
                    "category": "S",
                },
                "canonical_datatype": "STRING",
                "nullable": True,
                "primary_key_ordinal": None,
            },
        }
    ]

    run_three = _run(2)
    third_session = MagicMock()
    third_session.scalar.side_effect = [
        mapping._run_model(run_three),
        source_row,
        version_two,
    ]
    third_session.scalars.return_value = (asset_row,)
    third_terminal = SqlCatalogUnitOfWork(cast(Session, third_session)).publish_discovery(
        run_three.tenant_id,
        run_three.id,
        execution_token=run_three.id,
        expected_row_version=run_three.row_version,
        candidates=(candidate_a,),
        now=NOW + timedelta(seconds=22),
    )
    version_three = next(iter(third_session.add_all.call_args.args[0]))

    assert third_terminal is not None and third_terminal.result_summary == {
        "asset_count": 1,
        "changed_count": 1,
        "unchanged_count": 0,
        "not_observed_count": 0,
    }
    assert asset_row.id == stable_asset_id
    assert asset_row.current_version_number == 3
    assert version_three.version_number == 3
    assert version_three.id not in {version_one.id, version_two.id}
    assert version_three.fingerprint == version_one.fingerprint
    assert version_three.predecessor_version_id == version_two.id
    assert version_three.creating_run_id == run_three.id
    assert version_three.structured_diff[0]["change_type"] == ChangeType.FIELD_REMOVED.value
