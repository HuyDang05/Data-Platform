"""Phase 8 PDF missing, reactivation, and false-missing integration coverage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.use_cases.queries import ListDataAssetsV2
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalFileAssetCandidate,
    Checksum,
    ChecksumStatus,
    DataAsset,
    FileExternalIdentity,
    FileSourceProperties,
    FileTechnicalObservation,
    MetadataVersion,
    ObservationStatus,
    PdfProperties,
    ValidationStatus,
    canonicalize_file_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.models import DataAssetModel, MetadataVersionModel
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
FIRST_RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
VERSION_ID = UUID("33333333-3333-4333-8333-333333333333")


def _candidate(checksum: str = "a" * 64, *, size: int = 599) -> CanonicalFileAssetCandidate:
    observation = FileTechnicalObservation(
        identity=FileExternalIdentity("reports/annual-report.pdf"),
        display_name="annual-report.pdf",
        extension=".pdf",
        size_bytes=size,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", checksum),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.3", 1, False, False, "Annual", "Data Team"),
        source_properties=FileSourceProperties(last_modified=NOW, etag='"v1"'),
    )
    return canonicalize_file_observations("tenant-a", SOURCE_ID, (observation,))[0]


def _catalog_rows() -> tuple[DataAssetModel, MetadataVersionModel]:
    candidate = _candidate()
    version = MetadataVersion(
        id=VERSION_ID,
        tenant_id="tenant-a",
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
    )
    asset = DataAsset(
        id=candidate.asset_id,
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        external_identity=candidate.metadata.identity,
        external_identity_fingerprint=candidate.external_identity_fingerprint,
        display_name=candidate.metadata.display_name,
        asset_type=AssetType.PDF_DOCUMENT,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=VERSION_ID,
        current_version_number=1,
        current_fingerprint=candidate.fingerprint,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=FIRST_RUN_ID,
        row_version=1,
        current_validation_status=ValidationStatus.VALID,
        observation_status_run_id=FIRST_RUN_ID,
        observation_status_changed_at=NOW,
    )
    return mapping._asset_model(asset), mapping._metadata_model(version)


def _run(run_id: UUID, *, scope_version: int = 1) -> OperationRun:
    return OperationRun.queued(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=scope_version,
        correlation_id=run_id,
        created_at=NOW + timedelta(minutes=1),
        deadline_at=NOW + timedelta(minutes=5),
        run_id=run_id,
    ).start(execution_token=run_id, now=NOW + timedelta(minutes=1))


def _source() -> RegisteredSource:
    return RegisteredSource.register(
        tenant_id="tenant-a",
        name="PDF Demo",
        endpoint_fingerprint="f" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )


def _scope(version: int = 1, *, deny_reports: bool = False) -> FileDiscoveryScope:
    rules = [FileScopeRule(ScopeEffect.ALLOW, "**")]
    if deny_reports:
        rules.append(FileScopeRule(ScopeEffect.DENY, "reports/**"))
    return FileDiscoveryScope.create(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        version_number=version,
        rules=tuple(rules),
        created_by="tester",
        created_at=NOW,
    )


def _snapshot(
    run_time: datetime,
    candidate: CanonicalFileAssetCandidate | None = None,
    *,
    present: frozenset[str] | None = None,
    inconclusive: frozenset[str] = frozenset(),
    scope_version: int = 1,
) -> CompleteDiscoverySnapshot:
    candidates = () if candidate is None else (candidate,)
    present = (
        present
        if present is not None
        else frozenset(item.external_identity_fingerprint for item in candidates)
    )
    return CompleteDiscoverySnapshot(
        source_type=SourceType.PDF_COLLECTION,
        configuration_version=1,
        scope_version=scope_version,
        candidates=candidates,
        issues=(),
        present_identity_fingerprints=present,
        inconclusive_identity_fingerprints=inconclusive,
        scan_counters=ScanCounters(
            len(present),
            len(present),
            len(candidates) + len(inconclusive),
            len(candidates),
            0,
            0,
            0,
            len(inconclusive),
            0,
            0,
            0,
            0,
            0,
        ),
        completed_at=run_time,
    )


@pytest.mark.integration
def test_complete_snapshot_marks_missing_and_same_content_reactivation_reuses_identity() -> None:
    asset_row, _ = _catalog_rows()
    original_version = asset_row.current_metadata_version_id
    original_last_observed = asset_row.last_observed_at
    missing_id = UUID("44444444-4444-4444-8444-444444444444")
    missing_run = _run(missing_id)
    missing_session = MagicMock()
    missing_session.scalar.side_effect = [
        mapping._run_model(missing_run),
        mapping._source_model(_source()),
        mapping._scope_model(_scope()),
    ]
    missing_session.scalars.return_value = (asset_row,)

    missing = SqlCatalogUnitOfWork(cast(Session, missing_session)).publish_file_discovery(
        "tenant-a",
        missing_id,
        execution_token=missing_id,
        expected_row_version=missing_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )

    assert missing is not None and missing.result_summary is not None
    assert missing.result_summary["missing_count"] == 1
    assert asset_row.observation_status == ObservationStatus.NOT_OBSERVED.value
    assert asset_row.current_metadata_version_id == original_version
    assert asset_row.last_observed_at == original_last_observed
    assert asset_row.observation_status_run_id == missing_id

    restored_id = UUID("55555555-5555-4555-8555-555555555555")
    restored_run = _run(restored_id)
    restored_session = MagicMock()
    restored_session.scalar.side_effect = [
        mapping._run_model(restored_run),
        mapping._source_model(_source()),
    ]
    restored_session.scalars.return_value = (asset_row,)
    restored = SqlCatalogUnitOfWork(cast(Session, restored_session)).publish_file_discovery(
        "tenant-a",
        restored_id,
        execution_token=restored_id,
        expected_row_version=restored_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=3), _candidate()),
        now=NOW + timedelta(minutes=3),
    )

    assert restored is not None and restored.result_summary is not None
    assert restored.result_summary["reactivated_count"] == 1
    assert restored.result_summary["unchanged_count"] == 0
    assert asset_row.observation_status == ObservationStatus.ACTIVE.value
    assert asset_row.current_metadata_version_id == original_version
    assert asset_row.last_observed_run_id == restored_id
    restored_session.add_all.assert_not_called()


@pytest.mark.integration
def test_changed_content_reactivation_reuses_asset_and_adds_one_version() -> None:
    asset_row, current_version_row = _catalog_rows()
    asset_row.observation_status = ObservationStatus.NOT_OBSERVED.value
    changed = _candidate("b" * 64, size=719)
    run_id = UUID("66666666-6666-4666-8666-666666666666")
    run = _run(run_id)
    session = MagicMock()
    session.scalar.side_effect = [
        mapping._run_model(run),
        mapping._source_model(_source()),
        current_version_row,
    ]
    session.scalars.return_value = (asset_row,)

    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_file_discovery(
        "tenant-a",
        run_id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=2), changed),
        now=NOW + timedelta(minutes=2),
    )

    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["reactivated_count"] == 1
    assert terminal.result_summary["changed_count"] == 0
    assert asset_row.id == changed.asset_id
    assert asset_row.current_version_number == 2
    inserted = mapping._metadata_from_model(session.add_all.call_args.args[0][0])
    assert inserted.predecessor_version_id == VERSION_ID
    assert inserted.asset_id == asset_row.id


@pytest.mark.integration
def test_inconclusive_scope_change_and_failed_run_do_not_create_false_missing() -> None:
    asset_row, _ = _catalog_rows()
    identity = asset_row.external_identity_fingerprint
    original = (asset_row.observation_status, asset_row.row_version, asset_row.last_observed_run_id)

    inconclusive_id = UUID("77777777-7777-4777-8777-777777777777")
    inconclusive_run = _run(inconclusive_id)
    inconclusive_session = MagicMock()
    inconclusive_session.scalar.side_effect = [
        mapping._run_model(inconclusive_run),
        mapping._source_model(_source()),
    ]
    inconclusive_session.scalars.return_value = (asset_row,)
    terminal = SqlCatalogUnitOfWork(cast(Session, inconclusive_session)).publish_file_discovery(
        "tenant-a",
        inconclusive_id,
        execution_token=inconclusive_id,
        expected_row_version=inconclusive_run.row_version,
        snapshot=_snapshot(
            NOW + timedelta(minutes=2),
            present=frozenset({identity}),
            inconclusive=frozenset({identity}),
        ),
        now=NOW + timedelta(minutes=2),
    )
    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["missing_count"] == 0
    assert (
        asset_row.observation_status,
        asset_row.row_version,
        asset_row.last_observed_run_id,
    ) == original

    excluded_id = UUID("88888888-8888-4888-8888-888888888888")
    excluded_run = _run(excluded_id, scope_version=2)
    excluded_session = MagicMock()
    excluded_session.scalar.side_effect = [
        mapping._run_model(excluded_run),
        mapping._source_model(_source()),
        mapping._scope_model(_scope(2, deny_reports=True)),
    ]
    excluded_session.scalars.return_value = (asset_row,)
    excluded = SqlCatalogUnitOfWork(cast(Session, excluded_session)).publish_file_discovery(
        "tenant-a",
        excluded_id,
        execution_token=excluded_id,
        expected_row_version=excluded_run.row_version,
        snapshot=_snapshot(NOW + timedelta(minutes=3), scope_version=2),
        now=NOW + timedelta(minutes=3),
    )
    assert excluded is not None and excluded.result_summary is not None
    assert excluded.result_summary["missing_count"] == 0
    assert (
        asset_row.observation_status,
        asset_row.row_version,
        asset_row.last_observed_run_id,
    ) == original

    failed_id = UUID("99999999-9999-4999-8999-999999999999")
    failed_run = _run(failed_id)
    failed_session = MagicMock()
    failed_session.scalar.return_value = mapping._run_model(failed_run)
    assert SqlCatalogUnitOfWork(cast(Session, failed_session)).complete_discovery_failure(
        "tenant-a",
        failed_id,
        execution_token=failed_id,
        expected_row_version=failed_run.row_version,
        code="METADATA_COLLECTION_ERROR",
        message="Collection scan incomplete",
        retryable=False,
        now=NOW + timedelta(minutes=4),
    )
    assert failed_session.scalar.return_value.state == OperationState.FAILED.value
    assert (
        asset_row.observation_status,
        asset_row.row_version,
        asset_row.last_observed_run_id,
    ) == original
    failed_session.scalars.assert_not_called()


@pytest.mark.integration
def test_v2_asset_list_filters_missing_status_and_projects_path_and_observation_time() -> None:
    asset_row, _ = _catalog_rows()
    asset_row.observation_status = ObservationStatus.NOT_OBSERVED.value
    unit = MagicMock()
    unit.list_assets.return_value = (mapping._asset_from_model(asset_row),)
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    context = AccessContext(
        "dev-env",
        "tenant-a",
        "actor-a",
        UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
    )

    listed = ListDataAssetsV2(cast(CatalogRepository, repository)).execute(
        context,
        source_id=SOURCE_ID,
        asset_type="PDF_DOCUMENT",
        observation_status="NOT_OBSERVED",
        validation_status="VALID",
    )

    unit.list_assets.assert_called_once_with(
        "tenant-a",
        SOURCE_ID,
        AssetType.PDF_DOCUMENT,
        ObservationStatus.NOT_OBSERVED,
        ValidationStatus.VALID,
    )
    assert listed[0].observation_status == "NOT_OBSERVED"
    assert listed[0].last_observed_at == NOW
    assert listed[0].last_observed_run_id == FIRST_RUN_ID
    assert listed[0].external_identity.relative_path == "reports/annual-report.pdf"  # type: ignore[union-attr]
