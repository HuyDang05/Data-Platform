"""Gold-fixture vertical F003 MCP discovery flow."""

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
from data_platform.layer1.contracts.v3.assets import McpResourceIdentityV3, asset_summary_v3
from data_platform.layer1.contracts.v3.operations import McpDiscoveryResultV3
from data_platform.layer1.domain.metadata import canonicalize_capability_metadata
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
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.infrastructure.mcp.connector import FORBIDDEN_METHODS, DirectMcpConnector
from data_platform.layer1.infrastructure.mcp.server_definitions import LocalServerDefinitionResolver
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
RUN_ID = UUID("44444444-4444-4444-8444-444444444444")
CONNECTION_RUN_ID = UUID("55555555-5555-4555-8555-555555555555")
MANIFEST_PATH = Path("infra/fixtures/mcp/gold-v1.json")


@pytest.mark.e2e
def test_mcp_vertical_happy_path_matches_gold_manifest() -> None:
    manifest = cast(dict[str, Any], json.loads(MANIFEST_PATH.read_text(encoding="utf-8")))
    configuration = McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_TRUSTED_STDIO,
        profile="2025-11-25",
        endpoint=None,
        server_definition_ref=manifest["server_definition_ref"],
        credential_ref=None,
        max_pages=100,
        max_items=10_000,
        max_response_bytes=5_242_880,
        policy_version="f003-demo-v1",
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
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="customer-capabilities-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.MCP,
    )
    connector = DirectMcpConnector(FixedClock(NOW), LocalServerDefinitionResolver())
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
    )
    expected = manifest["expected_counts"]
    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.MCP,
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
        profile="2025-11-25",
        raw_snapshot_ref=scan.raw_snapshot_ref,
        service=scan.service,
    )
    queued = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("66666666-6666-4666-8666-666666666666"),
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

    assert access.profile == "2025-11-25"
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    result = McpDiscoveryResultV3.model_validate(terminal.result_summary)
    assert result.resource_count == expected["resources"]
    assert result.template_count == expected["resource_templates"]
    assert result.tool_count == expected["tools"]
    asset_rows = session.add_all.call_args_list[0].args[0]
    assert len(asset_rows) == (
        expected["active_mcp_resource_assets"] + expected["active_mcp_tool_assets"]
    )
    summaries = [asset_summary_v3(mapping._asset_from_model(row)) for row in asset_rows]
    uris = {
        cast(McpResourceIdentityV3, item.external_identity).uri
        for item in summaries
        if item.asset_type == "MCP_RESOURCE"
    }
    assert "crm://customers/{id}" in uris
    assert "crm://customers/{customer_id}/orders/{order_id}" in uris
    counts = scan.service["forbidden_method_counts"] if scan.service else {}
    assert counts == manifest["expected_forbidden_method_counts"]
    assert all(counts[method] == 0 for method in FORBIDDEN_METHODS)
