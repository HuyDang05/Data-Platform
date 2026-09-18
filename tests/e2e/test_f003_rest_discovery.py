"""Gold-fixture vertical F003 REST discovery flow."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.contracts.v3.assets import ApiOperationIdentityV3, asset_summary_v3
from data_platform.layer1.domain.metadata import canonicalize_capability_metadata
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.infrastructure.openapi.connector import DirectOpenApiConnector
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CONNECTION_RUN_ID = UUID("66666666-6666-4666-8222-222222222222")
MANIFEST_PATH = Path("infra/fixtures/openapi/gold-v1.json")


@pytest.mark.e2e
def test_rest_openapi_vertical_happy_path_matches_gold_manifest() -> None:
    manifest = cast(dict[str, Any], json.loads(MANIFEST_PATH.read_text(encoding="utf-8")))
    configuration = OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind="MANAGED_OBJECT",
        document_reference=manifest["root_reference"],
        service_base_url_override=None,
        credential_ref=None,
        allowed_origins=("https://fixtures.data-platform.local",),
        allow_relative=True,
        max_document_bytes=5_242_880,
        max_total_bytes=26_214_400,
        max_documents=20,
        max_reference_depth=32,
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        created_by="e2e-test",
        created_at=NOW,
    )
    scope = CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.API_OPERATION,
        rules=(
            CapabilityScopeRule(ScopeEffect.ALLOW, path_pattern="/**"),
            CapabilityScopeRule(ScopeEffect.DENY, path_pattern="/admin/**"),
        ),
        created_by="e2e-test",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="returns-api-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    )
    fetcher = CountingMetadataDocumentFetcher()
    connector = DirectOpenApiConnector(FixedClock(NOW), fetcher)
    credential = ResolvedHttpCredential()

    access = connector.test_connection(
        configuration,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )
    source = source.with_connection_result(
        configuration_version=1,
        run_id=CONNECTION_RUN_ID,
        succeeded=True,
        now=NOW + timedelta(seconds=1),
    )
    scan = connector.collect_metadata(
        configuration,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=60),
    )
    candidates = tuple(
        canonicalize_capability_metadata(source.tenant_id, source.id, observation)
        for observation in scan.observations
        if observation.asset_type.value == "API_OPERATION"
    )
    expected = manifest["expected_counts"]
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
            examined_count=scan.examined_count,
            in_scope_count=scan.included_count,
            candidate_count=len(candidates),
            added_count=len(candidates),
            unchanged_count=0,
            changed_count=0,
            reactivated_count=0,
            inconclusive_count=0,
            missing_count=0,
            skipped_non_pdf_count=0,
            warning_count=scan.warning_count,
            invalid_count=scan.invalid_count,
            failed_item_count=0,
        ),
        completed_at=NOW + timedelta(seconds=2),
        profile="3.1.1",
        raw_snapshot_ref=scan.raw_snapshot_ref,
        document_checksum=scan.document_checksum,
        service=scan.service,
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
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    terminal = unit.publish_complete_discovery(
        source.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        snapshot=snapshot,
        now=snapshot.completed_at,
    )

    assert access.profile == "3.1.1"
    assert fetcher.business_operation_requests == 0
    assert scan.examined_count == expected["examined_operations"]
    assert scan.included_count == expected["included_operations"]
    assert scan.excluded_count == expected["excluded_operations"]
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary is not None
    assert terminal.result_summary["result_type"] == "REST_DISCOVERY"
    assert terminal.result_summary["counters"]["included_count"] == expected["included_operations"]
    asset_rows = session.add_all.call_args_list[0].args[0]
    assert len(asset_rows) == expected["active_api_operation_assets"]
    summaries = [asset_summary_v3(mapping._asset_from_model(row)) for row in asset_rows]
    methods_and_paths = {
        (cast(ApiOperationIdentityV3, item.external_identity).method, item.external_identity.path)
        for item in summaries
    }
    assert ("GET", "/customers/{}") in methods_and_paths
    assert ("POST", "/admin/reindex") not in methods_and_paths
    assert ("POST", "/admin/{}") not in methods_and_paths
    assert scan.business_operation_requests == expected["business_operation_requests"]
