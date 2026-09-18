"""F003/US1 REST complete snapshot publication against a catalog unit of work."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


@pytest.mark.integration
def test_rest_complete_snapshot_publishes_api_operation_assets() -> None:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="returns-api-demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    )
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.API_OPERATION,
        identity=ApiOperationIdentity("GET", "/customers/{}"),
        display_name="GET /customers/{id}",
        metadata={"tags": ["customers"]},
        provenance={"json_pointer": "/paths/~1customers~1{id}/get"},
    )
    candidates = (
        canonicalize_capability_metadata(source.tenant_id, source.id, metadata),
    )
    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.REST_API,
        configuration_version=1,
        scope_version=1,
        candidates=candidates,
        issues=(),
        present_identity_fingerprints=frozenset(
            candidate.external_identity_fingerprint for candidate in candidates
        ),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(
            examined_count=1,
            in_scope_count=1,
            candidate_count=1,
            added_count=1,
            unchanged_count=0,
            changed_count=0,
            reactivated_count=0,
            inconclusive_count=0,
            missing_count=0,
            skipped_non_pdf_count=0,
            warning_count=0,
            invalid_count=0,
            failed_item_count=0,
        ),
        completed_at=NOW + timedelta(seconds=2),
        profile="3.1.1",
        raw_snapshot_ref="fixture://f003/openapi/v1/openapi.yaml",
        document_checksum="b" * 64,
        service={"title": "Customer 360 Returns API"},
    )
    queued = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    running = queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(running), mapping._source_model(source)]
    session.scalars.return_value = ()
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
        source.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        snapshot=snapshot,
        now=snapshot.completed_at,
    )
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary is not None
    assert terminal.result_summary["result_type"] == "REST_DISCOVERY"
    assert terminal.result_summary["counters"]["added_count"] == 1
