"""F003/US4 unchanged rerun and REST/MCP drift publication."""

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
    CanonicalCapabilityAssetCandidate,
    CanonicalCapabilityMetadata,
    ChangeType,
    DataAsset,
    McpToolIdentity,
    MetadataVersion,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
FIRST_RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CURRENT_VERSION_ID = UUID("33333333-3333-4333-8333-333333333333")


def _rest_candidate(*, schema_type: str = "string") -> CanonicalCapabilityAssetCandidate:
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.API_OPERATION,
        identity=ApiOperationIdentity("GET", "/customers/{id}"),
        display_name="GET /customers/{id}",
        metadata={
            "parameters": [
                {"name": "include", "in": "query", "required": False, "schema_type": schema_type}
            ],
            "security_requirements": [{"DemoApiKey": []}],
            "specification": {"profile": "3.1.1", "document_checksum": "a" * 64},
        },
        provenance={},
    )
    return canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, metadata)


def _tool_candidate(
    *,
    schema: dict[str, object] | None = None,
    annotations: dict[str, object] | None = None,
) -> CanonicalCapabilityAssetCandidate:
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("search_customer"),
        display_name="Search customer",
        metadata={
            "annotations": annotations or {"readOnlyHint": True},
            "input_schema": schema or {"type": "object"},
        },
        provenance={"policy_version": "f003-demo-v1"},
    )
    return canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, metadata)


def _existing(
    candidate: CanonicalCapabilityAssetCandidate,
) -> tuple[DataAsset, MetadataVersion]:
    version = MetadataVersion(
        id=CURRENT_VERSION_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        asset_id=candidate.asset_id,
        version_number=1,
        fingerprint=candidate.fingerprint,
        predecessor_version_id=None,
        creating_run_id=FIRST_RUN_ID,
        canonical_metadata=candidate.metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
        fingerprint_algorithm=candidate.fingerprint_algorithm,
    )
    asset = DataAsset(
        id=candidate.asset_id,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        external_identity=candidate.metadata.identity,
        external_identity_fingerprint=candidate.external_identity_fingerprint,
        display_name=candidate.metadata.display_name,
        asset_type=candidate.metadata.asset_type,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=version.id,
        current_version_number=1,
        current_fingerprint=candidate.fingerprint,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=FIRST_RUN_ID,
        row_version=1,
        observation_status_run_id=FIRST_RUN_ID,
        observation_status_changed_at=NOW,
        current_tool_risk=(
            ToolRiskClassification(str(candidate.metadata.metadata["tool_risk"]))
            if candidate.metadata.asset_type is AssetType.MCP_TOOL
            else None
        ),
        current_execution_policy=(
            ToolExecutionPolicy(str(candidate.metadata.metadata["execution_policy"]))
            if candidate.metadata.asset_type is AssetType.MCP_TOOL
            else None
        ),
    )
    return asset, version


def _run(
    run_id: UUID, source_type: SourceType = SourceType.REST_API
) -> tuple[OperationRun, RegisteredSource]:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=source_type,
    )
    run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=run_id,
        created_at=NOW + timedelta(minutes=1),
        deadline_at=NOW + timedelta(minutes=5),
        run_id=run_id,
    ).start(execution_token=run_id, now=NOW + timedelta(minutes=1))
    return run, source


def _snapshot(
    candidate: CanonicalCapabilityAssetCandidate,
    source_type: SourceType,
    run_time: datetime,
) -> CompleteDiscoverySnapshot:
    return CompleteDiscoverySnapshot(
        source_type=source_type,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=run_time,
        profile="3.1.1" if source_type is SourceType.REST_API else "2025-11-25",
    )


@pytest.mark.integration
def test_unchanged_capability_rerun_does_not_insert_a_version() -> None:
    candidate = _rest_candidate()
    existing, _ = _existing(candidate)
    run_id = UUID("44444444-4444-4444-8444-444444444444")
    run, source = _run(run_id)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run), mapping._source_model(source)]
    session.scalars.return_value = (asset_row,)
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
        "synthetic-tenant",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(candidate, SourceType.REST_API, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary is not None
    assert terminal.result_summary["counters"]["unchanged_count"] == 1
    assert asset_row.current_version_number == 1
    session.add_all.assert_not_called()


@pytest.mark.integration
def test_rest_schema_and_security_drift_creates_one_next_version() -> None:
    original = _rest_candidate()
    changed = canonicalize_capability_metadata(
        "synthetic-tenant",
        SOURCE_ID,
        CanonicalCapabilityMetadata(
            asset_type=AssetType.API_OPERATION,
            identity=ApiOperationIdentity("GET", "/customers/{id}"),
            display_name="GET /customers/{id}",
            metadata={
                "parameters": [
                    {
                        "name": "include",
                        "in": "query",
                        "required": False,
                        "schema_type": "integer",
                    }
                ],
                "security_requirements": [{"DemoOAuth": ["returns:read"]}],
            },
            provenance={},
        ),
    )
    existing, current = _existing(original)
    run_id = UUID("55555555-5555-4555-8555-555555555555")
    run, source = _run(run_id)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [
        mapping._run_model(run),
        mapping._source_model(source),
        mapping._metadata_model(current),
    ]
    session.scalars.return_value = (asset_row,)
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
        "synthetic-tenant",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(changed, SourceType.REST_API, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )
    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["counters"]["changed_count"] == 1
    assert asset_row.current_version_number == 2
    inserted = mapping._metadata_from_model(session.add_all.call_args.args[0][0])
    assert inserted.version_number == 2
    assert {item.change_type for item in inserted.structured_diff} >= {
        ChangeType.SCHEMA_CHANGED,
        ChangeType.SECURITY_CHANGED,
    }


@pytest.mark.integration
def test_mcp_schema_and_policy_drift_creates_one_next_version() -> None:
    original = _tool_candidate()
    changed = _tool_candidate(
        schema={"type": "object", "properties": {"limit": {"type": "integer"}}},
        annotations={"destructiveHint": True},
    )
    existing, current = _existing(original)
    run_id = UUID("66666666-6666-4666-8666-666666666666")
    run, source = _run(run_id, SourceType.MCP)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [
        mapping._run_model(run),
        mapping._source_model(source),
        mapping._metadata_model(current),
    ]
    session.scalars.return_value = (asset_row,)
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
        "synthetic-tenant",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(changed, SourceType.MCP, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )
    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["counters"]["changed_count"] == 1
    inserted = mapping._metadata_from_model(session.add_all.call_args.args[0][0])
    assert {item.change_type for item in inserted.structured_diff} >= {
        ChangeType.SCHEMA_CHANGED,
        ChangeType.POLICY_CHANGED,
    }
