"""F003/US4 complete missing, deprecation, reactivation and incomplete guards."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalCapabilityAssetCandidate,
    CanonicalCapabilityMetadata,
    DataAsset,
    McpToolIdentity,
    MetadataVersion,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
FIRST_RUN_ID = UUID("44444444-4444-4444-8444-444444444444")
VERSION_ID = UUID("55555555-5555-4555-8555-555555555555")


def _candidate() -> CanonicalCapabilityAssetCandidate:
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("ambiguous_tool"),
        display_name="Ambiguous tool",
        metadata={"input_schema": {"type": "object"}},
        provenance={"policy_version": "f003-demo-v1"},
    )
    return canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, metadata)


def _scope() -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=(
            CapabilityScopeRule(
                effect=ScopeEffect.ALLOW,
                capability_kinds=(CapabilityKind.TOOL,),
                identity_pattern="*",
            ),
        ),
        created_by="tester",
        created_at=NOW,
    )


def _existing(candidate: CanonicalCapabilityAssetCandidate) -> tuple[DataAsset, MetadataVersion]:
    version = MetadataVersion(
        id=VERSION_ID,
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
        current_tool_risk=ToolRiskClassification(str(candidate.metadata.metadata["tool_risk"])),
        current_execution_policy=ToolExecutionPolicy(
            str(candidate.metadata.metadata["execution_policy"])
        ),
    )
    return asset, version


def _run(run_id: UUID) -> tuple[OperationRun, RegisteredSource]:
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="mcp-demo",
        endpoint_fingerprint="c" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.MCP,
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


def _empty_snapshot(run_time: datetime) -> CompleteDiscoverySnapshot:
    return CompleteDiscoverySnapshot(
        source_type=SourceType.MCP,
        configuration_version=1,
        scope_version=1,
        candidates=(),
        issues=(),
        present_identity_fingerprints=frozenset(),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=run_time,
        profile="2025-11-25",
    )


def _present_snapshot(
    candidate: CanonicalCapabilityAssetCandidate, run_time: datetime
) -> CompleteDiscoverySnapshot:
    return CompleteDiscoverySnapshot(
        source_type=SourceType.MCP,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=run_time,
        profile="2025-11-25",
    )


@pytest.mark.integration
def test_complete_absence_marks_missing_then_deprecates_on_third_scan() -> None:
    candidate = _candidate()
    existing, _ = _existing(candidate)
    asset_row = mapping._asset_model(existing)
    scope = mapping._scope_model(_scope())
    for index, run_id in enumerate(
        (
            UUID("66666666-6666-4666-8666-666666666666"),
            UUID("77777777-7777-4777-8777-777777777777"),
            UUID("88888888-8888-4888-8888-888888888888"),
        ),
        start=1,
    ):
        run, source = _run(run_id)
        session = MagicMock()
        session.scalar.side_effect = [
            mapping._run_model(run),
            mapping._source_model(source),
            scope,
        ]
        session.scalars.return_value = (asset_row,)
        terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
            "synthetic-tenant",
            run.id,
            execution_token=run_id,
            expected_row_version=run.row_version,
            snapshot=_empty_snapshot(NOW + timedelta(minutes=index)),
            now=NOW + timedelta(minutes=index),
        )
        assert terminal is not None and terminal.result_summary is not None
        assert terminal.result_summary["counters"]["missing_count"] == 1
        asset_row = mapping._asset_model(mapping._asset_from_model(asset_row))
    assert asset_row.observation_status == ObservationStatus.DEPRECATED.value
    assert asset_row.consecutive_missing_count == 3
    assert asset_row.current_version_number == 1


@pytest.mark.integration
def test_reactivation_resets_missing_count_without_new_version() -> None:
    candidate = _candidate()
    existing, _ = _existing(candidate)
    existing = replace(
        existing,
        observation_status=ObservationStatus.NOT_OBSERVED,
        consecutive_missing_count=2,
    )
    run_id = UUID("99999999-9999-4999-8999-999999999999")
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
        snapshot=_present_snapshot(candidate, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )
    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["counters"]["reactivated_count"] == 1
    assert asset_row.observation_status == ObservationStatus.ACTIVE.value
    assert asset_row.consecutive_missing_count == 0
    assert asset_row.current_version_number == 1
    session.add_all.assert_not_called()


@pytest.mark.integration
def test_failed_discovery_does_not_create_missing() -> None:
    candidate = _candidate()
    existing, _ = _existing(candidate)
    asset_row = mapping._asset_model(existing)
    run_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    run, _source = _run(run_id)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run)]
    session.scalars.return_value = (asset_row,)
    effective = SqlCatalogUnitOfWork(cast(Session, session)).complete_discovery_failure(
        "synthetic-tenant",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        code="DISCOVERY_INCOMPLETE",
        message="Capability listing was incomplete",
        retryable=False,
        now=NOW + timedelta(minutes=2),
    )
    assert effective is True
    assert asset_row.observation_status == ObservationStatus.ACTIVE.value
    assert asset_row.consecutive_missing_count == 0
    session.add_all.assert_not_called()
