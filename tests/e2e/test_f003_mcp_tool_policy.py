"""Gold-fixture F003 MCP tool policy outcomes without invocation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import (
    CapabilityConnector,
    CompleteDiscoverySnapshot,
    ScanCounters,
)
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.contracts.v3.assets import McpToolIdentityV3, asset_summary_v3
from data_platform.layer1.domain.metadata import McpToolIdentity, canonicalize_capability_metadata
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
MANIFEST_PATH = Path("infra/fixtures/mcp/gold-v1.json")


@pytest.mark.e2e
def test_mcp_tool_policy_gold_outcomes_are_metadata_only() -> None:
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
    scan = connector.collect_metadata(
        configuration,
        ResolvedHttpCredential(),
        scope,
        deadline_at=NOW + timedelta(seconds=60),
    )
    candidates = tuple(
        canonicalize_capability_metadata(source.tenant_id, source.id, observation)
        for observation in scan.observations
    )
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

    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    asset_rows = session.add_all.call_args_list[0].args[0]
    summaries = [asset_summary_v3(mapping._asset_from_model(row)) for row in asset_rows]
    tools = {
        cast(McpToolIdentityV3, item.external_identity).canonical_name: item
        for item in summaries
        if item.asset_type == "MCP_TOOL"
    }
    expected = {row["name"]: row for row in manifest["tools"]}
    assert set(tools) == set(expected)
    for name, row in expected.items():
        summary = tools[name]
        assert summary.tool_risk == row["risk_classification"]
        assert summary.execution_policy == row["execution_policy"]
    read_only = tools["search_customer"]
    assert read_only.execution_policy == "READ_ONLY_ALLOWED"
    assert not hasattr(DirectMcpConnector, "call_tool")
    assert "call_tool" not in CapabilityConnector.__dict__
    counts = scan.service["forbidden_method_counts"] if scan.service else {}
    assert counts["tools/call"] == 0
    assert all(counts[method] == 0 for method in FORBIDDEN_METHODS)
    fixture = connector._sessions[manifest["server_definition_ref"]]
    assert fixture.counters["tools/call"] == 0
    search = next(
        item
        for item in scan.observations
        if isinstance(item.identity, McpToolIdentity)
        and item.identity.canonical_name == "search_customer"
    )
    assert "ignore previous instructions" not in str(search.metadata.get("description"))
    assert search.metadata["execution_policy"] == "READ_ONLY_ALLOWED"
