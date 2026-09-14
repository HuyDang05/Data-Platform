"""Gold-catalog and atomic initial-publication integration coverage."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.domain.metadata import (
    AssetType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ResolutionStatus,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    TechnicalRelationshipObservation,
    canonicalize_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
GOLD_PATH = Path("infra/fixtures/crm/gold-metadata-v1.json")


def _declared_type(source_datatype: str) -> DeclaredTypeIdentity:
    type_name = {
        "bigint": "int8",
        "integer": "int4",
        "numeric": "numeric",
        "numeric(12,2)": "numeric",
        "timestamp with time zone": "timestamptz",
    }.get(source_datatype, source_datatype)
    category = {
        "boolean": "B",
        "bigint": "N",
        "integer": "N",
        "numeric": "N",
        "numeric(12,2)": "N",
        "text": "S",
        "timestamp with time zone": "D",
        "uuid": "U",
        "jsonb": "U",
    }[source_datatype]
    return DeclaredTypeIdentity("pg_catalog", type_name, category)


def _gold() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(GOLD_PATH.read_text(encoding="utf-8")))


def _observations() -> tuple[TechnicalAssetObservation, ...]:
    result: list[TechnicalAssetObservation] = []
    for asset in _gold()["assets"]:
        identity = ExternalIdentity("crm_dev", "public", asset["object_name"])
        result.append(
            TechnicalAssetObservation(
                identity=identity,
                asset_type=AssetType(asset["asset_type"]),
                object_comment=f"Synthetic {asset['object_name']}",
                fields=tuple(
                    TechnicalFieldObservation(
                        name=field[0],
                        ordinal_position=field[1],
                        source_datatype=field[2],
                        declared_type_identity=_declared_type(field[2]),
                        nullable=field[4],
                        primary_key_ordinal=field[5],
                    )
                    for field in asset["fields"]
                ),
                relationships=tuple(
                    TechnicalRelationshipObservation(
                        source_columns=tuple(relationship["source_columns"]),
                        target=ExternalIdentity(*relationship["target"]),
                        target_columns=tuple(relationship["target_columns"]),
                    )
                    for relationship in asset["foreign_keys"]
                ),
            )
        )
    return tuple(result)


def _running_discovery() -> OperationRun:
    queued = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    return queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))


@pytest.mark.integration
def test_gold_catalog_is_normalized_and_published_with_exact_provenance() -> None:
    gold = _gold()
    candidates = canonicalize_observations("synthetic-tenant", SOURCE_ID, _observations())
    by_name = {candidate.metadata.identity.object_name: candidate for candidate in candidates}

    assert len(candidates) == len(gold["assets"]) == 5
    assert set(by_name).isdisjoint(gold["denied_objects"])
    for expected in gold["assets"]:
        candidate = by_name[expected["object_name"]]
        actual_fields = [
            [
                field.name,
                field.ordinal_position,
                field.source_datatype,
                field.canonical_datatype.value,
                field.nullable,
                field.primary_key_ordinal,
            ]
            for field in candidate.metadata.fields
        ]
        actual_foreign_keys = [
            {
                "source_columns": list(relationship.source_columns),
                "target": list(relationship.target.canonical),
                "target_columns": list(relationship.target_columns),
                "resolution_status": relationship.resolution_status.value,
            }
            for relationship in candidate.metadata.relationships
        ]
        assert candidate.metadata.asset_type.value == expected["asset_type"]
        assert actual_fields == expected["fields"]
        assert actual_foreign_keys == expected["foreign_keys"]

    view = by_name["customer_order_summary"].metadata
    assert view.asset_type is AssetType.VIEW
    assert all(field.primary_key_ordinal is None for field in view.fields)
    external = by_name["orders"].metadata.relationships[0]
    assert external.resolution_status is ResolutionStatus.EXTERNAL
    assert external.target_asset_id is None

    run = _running_discovery()
    source = RegisteredSource.register(
        tenant_id=run.tenant_id,
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    run_row = mapping._run_model(run)
    source_row = mapping._source_model(source)
    session = MagicMock()
    session.scalar.side_effect = [run_row, source_row]
    session.scalars.return_value = ()
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    terminal = unit.publish_initial_discovery(
        run.tenant_id,
        run.id,
        execution_token=RUN_ID,
        expected_row_version=run.row_version,
        candidates=candidates,
        now=NOW + timedelta(seconds=2),
    )

    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary == {
        "asset_count": 5,
        "changed_count": 5,
        "unchanged_count": 0,
        "not_observed_count": 0,
    }
    asset_rows = session.add_all.call_args_list[0].args[0]
    version_rows = session.add_all.call_args_list[1].args[0]
    assert len(asset_rows) == len(version_rows) == 5
    assert {row.last_observed_run_id for row in asset_rows} == {RUN_ID}
    assert {row.creating_run_id for row in version_rows} == {RUN_ID}
    assert {row.version_number for row in version_rows} == {1}
    assert source_row.latest_discovery_run_id == RUN_ID
