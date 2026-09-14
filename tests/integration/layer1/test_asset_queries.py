"""US6 tenant-scoped canonical asset query integration tests."""

from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import UTC, datetime
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.use_cases.queries import (
    GetDataAsset,
    ListAssetVersions,
    ListDataAssets,
)
from data_platform.layer1.domain.metadata import (
    AssetRelationship,
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    MetadataVersion,
    ObservationStatus,
    ResolutionStatus,
    SchemaField,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
TABLE_ID = UUID("44444444-4444-4444-8444-444444444444")
VIEW_ID = UUID("66666666-6666-4666-8666-666666666666")
TABLE_VERSION_ID = UUID("55555555-5555-4555-8555-555555555555")
VIEW_VERSION_ID = UUID("77777777-7777-4777-8777-777777777777")
TABLE_VERSION_2_ID = UUID("88888888-8888-4888-8888-888888888888")
CONTEXT = AccessContext(
    environment_id="f001-test",
    tenant_id="synthetic-tenant",
    actor_id="local-developer",
    correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
)


def _values(
    asset_id: UUID,
    version_id: UUID,
    name: str,
    asset_type: AssetType,
    *,
    primary_key: bool,
) -> tuple[DataAsset, MetadataVersion]:
    identity = ExternalIdentity("crm_dev", "public", name)
    relationship = (
        (
            AssetRelationship(
                source_columns=("customer_id",),
                target=ExternalIdentity("crm_dev", "public", "customer"),
                target_columns=("id",),
                resolution_status=ResolutionStatus.RESOLVED,
                target_asset_id=TABLE_ID,
            ),
        )
        if name == "orders"
        else ()
    )
    metadata = CanonicalMetadata(
        asset_type=asset_type,
        identity=identity,
        object_comment=f"Synthetic {name}",
        fields=(
            SchemaField(
                name="id",
                ordinal_position=1,
                source_datatype="bigint",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                canonical_datatype=CanonicalDataType.INTEGER,
                nullable=not primary_key,
                primary_key_ordinal=1 if primary_key else None,
            ),
        ),
        relationships=relationship,
    )
    version = MetadataVersion(
        id=version_id,
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="b" * 64 if asset_type is AssetType.TABLE else "c" * 64,
        predecessor_version_id=None,
        creating_run_id=RUN_ID,
        canonical_metadata=metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
    )
    asset = DataAsset(
        id=asset_id,
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="a" * 64,
        display_name=name,
        asset_type=asset_type,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=version_id,
        current_version_number=1,
        current_fingerprint=version.fingerprint,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        row_version=1,
    )
    return asset, version


def _repository(unit: MagicMock) -> CatalogRepository:
    repository = MagicMock()
    transaction = MagicMock(spec=AbstractContextManager)
    transaction.__enter__.return_value = unit
    transaction.__exit__.return_value = False
    repository.transaction.return_value = transaction
    return cast(CatalogRepository, repository)


@pytest.mark.integration
def test_queries_map_filtered_table_view_details_and_version_provenance() -> None:
    table, table_version = _values(
        TABLE_ID, TABLE_VERSION_ID, "orders", AssetType.TABLE, primary_key=True
    )
    table_version_2 = replace(
        table_version,
        id=TABLE_VERSION_2_ID,
        version_number=2,
        fingerprint="d" * 64,
        predecessor_version_id=TABLE_VERSION_ID,
    )
    table = replace(
        table,
        current_metadata_version_id=TABLE_VERSION_2_ID,
        current_version_number=2,
        current_fingerprint=table_version_2.fingerprint,
    )
    view, view_version = _values(
        VIEW_ID, VIEW_VERSION_ID, "customer_order_summary", AssetType.VIEW, primary_key=False
    )
    unit = MagicMock()
    unit.list_assets.return_value = (table, view)
    unit.get_asset.side_effect = (table, view, table)
    unit.get_current_version.side_effect = (table_version_2, view_version)
    unit.list_versions.return_value = (table_version_2, table_version)
    repository = _repository(unit)

    listed = ListDataAssets(repository).execute(
        CONTEXT,
        source_id=SOURCE_ID,
        asset_type="TABLE",
        observation_status="ACTIVE",
    )
    table_detail = GetDataAsset(repository).execute(TABLE_ID, CONTEXT)
    view_detail = GetDataAsset(repository).execute(VIEW_ID, CONTEXT)
    history = ListAssetVersions(repository).execute(TABLE_ID, CONTEXT)

    assert [item.asset_id for item in listed] == [TABLE_ID, VIEW_ID]
    unit.list_assets.assert_called_once_with(
        CONTEXT.tenant_id,
        SOURCE_ID,
        AssetType.TABLE,
        ObservationStatus.ACTIVE,
    )
    assert table_detail.metadata.fields[0].primary_key_ordinal == 1
    assert table_detail.metadata.relationships[0].target_asset_id == TABLE_ID
    assert table_detail.metadata.version_number == 2
    assert view_detail.asset.asset_type == "VIEW"
    assert view_detail.metadata.fields[0].primary_key_ordinal is None
    assert [item.version_number for item in history] == [2, 1]
    assert {item.creating_run_id for item in history} == {RUN_ID}


@pytest.mark.integration
def test_sql_repository_applies_all_filters_and_current_version_identity() -> None:
    table, version = _values(
        TABLE_ID, TABLE_VERSION_ID, "orders", AssetType.TABLE, primary_key=True
    )
    session = MagicMock()
    session.scalars.side_effect = (
        (mapping._asset_model(table),),
        (mapping._metadata_model(version),),
    )
    session.scalar.return_value = mapping._metadata_model(version)
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    assert unit.list_assets(
        CONTEXT.tenant_id,
        SOURCE_ID,
        AssetType.TABLE,
        ObservationStatus.ACTIVE,
    ) == (table,)
    assert unit.get_current_version(CONTEXT.tenant_id, TABLE_ID, TABLE_VERSION_ID) == version
    assert unit.list_versions(CONTEXT.tenant_id, TABLE_ID) == (version,)

    list_statement = session.scalars.call_args_list[0].args[0]
    list_sql = str(list_statement)
    list_values = set(list_statement.compile().params.values())
    assert all(
        column in list_sql
        for column in ("tenant_id", "source_id", "asset_type", "observation_status")
    )
    assert {CONTEXT.tenant_id, SOURCE_ID, "TABLE", "ACTIVE"} <= list_values
    current_sql = str(session.scalar.call_args.args[0])
    assert all(
        column in current_sql for column in ("tenant_id", "asset_id", "metadata_versions.id")
    )
    history_sql = str(session.scalars.call_args_list[1].args[0])
    assert "version_number DESC" in history_sql
