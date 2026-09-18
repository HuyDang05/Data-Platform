"""Combined REST/MCP drift, missing, and incomplete last-known-good E2E."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.application.use_cases.queries import CompareAssetVersionsV3
from data_platform.layer1.contracts.errors import CapabilityContractError
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    McpToolIdentity,
    ObservationStatus,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    ConfigurationKind,
    McpSourceConfiguration,
    OpenApiSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.infrastructure.mcp.connector import DirectMcpConnector, fixture_server
from data_platform.layer1.infrastructure.mcp.server_definitions import LocalServerDefinitionResolver
from data_platform.layer1.infrastructure.openapi.connector import DirectOpenApiConnector
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
REST_SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
MCP_SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")


def _rest_config(reference: str, source_id: UUID = REST_SOURCE_ID) -> object:
    return OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind="MANAGED_OBJECT",
        document_reference=reference,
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
        source_id=source_id,
        version_number=1,
        created_by="e2e-test",
        created_at=NOW,
    )


def _rest_scope(source_id: UUID = REST_SOURCE_ID) -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        scope_kind=ScopeKind.API_OPERATION,
        rules=(
            CapabilityScopeRule(ScopeEffect.ALLOW, path_pattern="/**"),
            CapabilityScopeRule(ScopeEffect.DENY, path_pattern="/admin/**"),
        ),
        created_by="e2e-test",
        created_at=NOW,
    )


def _mcp_config(source_id: UUID = MCP_SOURCE_ID) -> object:
    return McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_TRUSTED_STDIO,
        profile="2025-11-25",
        endpoint=None,
        server_definition_ref="fixture://f003/mcp/customer-server-v1",
        credential_ref=None,
        max_pages=100,
        max_items=10_000,
        max_response_bytes=5_242_880,
        policy_version="f003-demo-v1",
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        created_by="e2e-test",
        created_at=NOW,
    )


def _mcp_scope(source_id: UUID = MCP_SOURCE_ID) -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=(
            CapabilityScopeRule(
                effect=ScopeEffect.ALLOW,
                capability_kinds=(
                    CapabilityKind.RESOURCE,
                    CapabilityKind.RESOURCE_TEMPLATE,
                    CapabilityKind.TOOL,
                ),
                identity_pattern="*",
            ),
        ),
        created_by="e2e-test",
        created_at=NOW,
    )


def _scan_counters(count: int) -> ScanCounters:
    return ScanCounters(count, count, count, count, 0, 0, 0, 0, 0, 0, 0, 0, 0)


@pytest.mark.e2e
def test_rest_and_mcp_drift_missing_and_incomplete_keep_last_known_good() -> None:
    rest_connector = DirectOpenApiConnector(FixedClock(NOW), CountingMetadataDocumentFetcher())
    rest_v1 = rest_connector.collect_metadata(
        _rest_config("fixture://f003/openapi/v1/openapi.yaml"),
        ResolvedHttpCredential(),
        _rest_scope(),
        deadline_at=NOW + timedelta(seconds=30),
    )
    rest_v2 = rest_connector.collect_metadata(
        _rest_config("fixture://f003/openapi/v2/openapi.yaml"),
        ResolvedHttpCredential(),
        _rest_scope(),
        deadline_at=NOW + timedelta(seconds=30),
    )
    rest_first = next(
        canonicalize_capability_metadata("synthetic-tenant", REST_SOURCE_ID, item)
        for item in rest_v1.observations
        if isinstance(item.identity, ApiOperationIdentity)
        and item.identity.method == "GET"
        and "customers" in item.identity.path
    )
    rest_second = next(
        canonicalize_capability_metadata("synthetic-tenant", REST_SOURCE_ID, item)
        for item in rest_v2.observations
        if isinstance(item.identity, ApiOperationIdentity)
        and item.identity.method == "GET"
        and "customers" in item.identity.path
    )
    assert rest_first.asset_id == rest_second.asset_id
    assert rest_first.fingerprint != rest_second.fingerprint
    assert rest_v1.business_operation_requests == 0
    assert rest_v2.business_operation_requests == 0

    mcp_v1 = DirectMcpConnector(
        FixedClock(NOW),
        LocalServerDefinitionResolver(),
        sessions={"fixture://f003/mcp/customer-server-v1": fixture_server("gold")},
    ).collect_metadata(
        _mcp_config(),
        ResolvedHttpCredential(),
        _mcp_scope(),
        deadline_at=NOW + timedelta(seconds=30),
    )
    mcp_v2 = DirectMcpConnector(
        FixedClock(NOW),
        LocalServerDefinitionResolver(),
        sessions={"fixture://f003/mcp/customer-server-v1": fixture_server("gold_v2")},
    ).collect_metadata(
        _mcp_config(),
        ResolvedHttpCredential(),
        _mcp_scope(),
        deadline_at=NOW + timedelta(seconds=30),
    )
    mcp_first = next(
        canonicalize_capability_metadata("synthetic-tenant", MCP_SOURCE_ID, item)
        for item in mcp_v1.observations
        if isinstance(item.identity, McpToolIdentity)
        and item.identity.canonical_name == "search_customer"
    )
    mcp_second = next(
        canonicalize_capability_metadata("synthetic-tenant", MCP_SOURCE_ID, item)
        for item in mcp_v2.observations
        if isinstance(item.identity, McpToolIdentity)
        and item.identity.canonical_name == "search_customer"
    )
    assert mcp_first.asset_id == mcp_second.asset_id
    assert mcp_first.fingerprint != mcp_second.fingerprint
    assert (
        mcp_v1.service is not None and mcp_v1.service["forbidden_method_counts"]["tools/call"] == 0
    )

    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="mcp-demo",
        endpoint_fingerprint="c" * 64,
        created_at=NOW,
        source_id=MCP_SOURCE_ID,
        source_type=SourceType.MCP,
    )
    first_run_id = UUID("44444444-4444-4444-8444-444444444444")
    first_run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=first_run_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=first_run_id,
    ).start(execution_token=first_run_id, now=NOW + timedelta(seconds=1))
    first_session = MagicMock()
    first_session.scalar.side_effect = [
        mapping._run_model(first_run),
        mapping._source_model(source),
    ]
    first_session.scalars.return_value = ()
    first_snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.MCP,
        configuration_version=1,
        scope_version=1,
        candidates=(mcp_first,),
        issues=(),
        present_identity_fingerprints=frozenset({mcp_first.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=_scan_counters(1),
        completed_at=NOW + timedelta(seconds=2),
        profile="2025-11-25",
    )
    first_terminal = SqlCatalogUnitOfWork(cast(Session, first_session)).publish_complete_discovery(
        source.tenant_id,
        first_run_id,
        execution_token=first_run_id,
        expected_row_version=first_run.row_version,
        snapshot=first_snapshot,
        now=first_snapshot.completed_at,
    )
    assert first_terminal is not None and first_terminal.state is OperationState.SUCCEEDED
    asset_row = first_session.add_all.call_args_list[0].args[0][0]
    version_row = first_session.add_all.call_args_list[1].args[0][0]

    second_run_id = UUID("55555555-5555-4555-8555-555555555555")
    second_run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=second_run_id,
        created_at=NOW + timedelta(minutes=1),
        deadline_at=NOW + timedelta(minutes=3),
        run_id=second_run_id,
    ).start(execution_token=second_run_id, now=NOW + timedelta(minutes=1))
    second_session = MagicMock()
    second_session.scalar.side_effect = [
        mapping._run_model(second_run),
        mapping._source_model(source),
        version_row,
    ]
    second_session.scalars.return_value = (asset_row,)
    second_snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.MCP,
        configuration_version=1,
        scope_version=1,
        candidates=(mcp_second,),
        issues=(),
        present_identity_fingerprints=frozenset({mcp_second.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=_scan_counters(1),
        completed_at=NOW + timedelta(minutes=2),
        profile="2025-11-25",
    )
    second_terminal = SqlCatalogUnitOfWork(
        cast(Session, second_session)
    ).publish_complete_discovery(
        source.tenant_id,
        second_run_id,
        execution_token=second_run_id,
        expected_row_version=second_run.row_version,
        snapshot=second_snapshot,
        now=second_snapshot.completed_at,
    )
    assert second_terminal is not None
    assert second_terminal.result_summary is not None
    assert second_terminal.result_summary["counters"]["changed_count"] == 1
    next_version = mapping._metadata_from_model(second_session.add_all.call_args.args[0][0])
    assert next_version.version_number == 2
    catalog = MagicMock()
    catalog.transaction.return_value.__enter__.return_value.get_asset.return_value = (
        mapping._asset_from_model(asset_row)
    )
    catalog.transaction.return_value.__enter__.return_value.list_versions.return_value = (
        mapping._metadata_from_model(version_row),
        next_version,
    )
    comparison = CompareAssetVersionsV3(catalog).execute(
        asset_row.id,
        AccessContext(
            environment_id="f001-test",
            tenant_id="synthetic-tenant",
            actor_id="e2e-tester",
            correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        ),
        from_version=1,
        to_version=2,
    )
    assert comparison.asset_id == asset_row.id
    assert any(item.change_type == "SCHEMA_CHANGED" for item in comparison.changes)

    missing_run_id = UUID("66666666-6666-4666-8666-666666666666")
    missing_run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=missing_run_id,
        created_at=NOW + timedelta(minutes=3),
        deadline_at=NOW + timedelta(minutes=5),
        run_id=missing_run_id,
    ).start(execution_token=missing_run_id, now=NOW + timedelta(minutes=3))
    missing_session = MagicMock()
    missing_session.scalar.side_effect = [
        mapping._run_model(missing_run),
        mapping._source_model(source),
        mapping._scope_model(_mcp_scope()),
    ]
    missing_session.scalars.return_value = (asset_row,)
    missing_terminal = SqlCatalogUnitOfWork(
        cast(Session, missing_session)
    ).publish_complete_discovery(
        source.tenant_id,
        missing_run_id,
        execution_token=missing_run_id,
        expected_row_version=missing_run.row_version,
        snapshot=CompleteDiscoverySnapshot(
            source_type=SourceType.MCP,
            configuration_version=1,
            scope_version=1,
            candidates=(),
            issues=(),
            present_identity_fingerprints=frozenset(),
            inconclusive_identity_fingerprints=frozenset(),
            scan_counters=_scan_counters(0),
            completed_at=NOW + timedelta(minutes=4),
            profile="2025-11-25",
        ),
        now=NOW + timedelta(minutes=4),
    )
    assert missing_terminal is not None
    assert mapping._asset_from_model(asset_row).observation_status is ObservationStatus.NOT_OBSERVED
    last_fingerprint = asset_row.current_fingerprint

    fail_run_id = UUID("77777777-7777-4777-8777-777777777777")
    fail_run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=fail_run_id,
        created_at=NOW + timedelta(minutes=5),
        deadline_at=NOW + timedelta(minutes=7),
        run_id=fail_run_id,
    ).start(execution_token=fail_run_id, now=NOW + timedelta(minutes=5))
    fail_session = MagicMock()
    fail_session.scalar.side_effect = [mapping._run_model(fail_run)]
    with pytest.raises(CapabilityContractError):
        DirectMcpConnector(
            FixedClock(NOW),
            LocalServerDefinitionResolver(),
            sessions={"fixture://f003/mcp/customer-server-v1": fixture_server("disconnect")},
        ).collect_metadata(
            _mcp_config(),
            ResolvedHttpCredential(),
            _mcp_scope(),
            deadline_at=NOW + timedelta(seconds=30),
        )
    SqlCatalogUnitOfWork(cast(Session, fail_session)).complete_discovery_failure(
        source.tenant_id,
        fail_run_id,
        execution_token=fail_run_id,
        expected_row_version=fail_run.row_version,
        code="DISCOVERY_INCOMPLETE",
        message="Capability listing was incomplete",
        retryable=False,
        now=NOW + timedelta(minutes=6),
    )
    assert asset_row.current_fingerprint == last_fingerprint
    assert mapping._asset_from_model(asset_row).observation_status is ObservationStatus.NOT_OBSERVED
