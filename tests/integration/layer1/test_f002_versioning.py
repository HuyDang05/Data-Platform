"""Phase 7 PDF rediscovery and immutable version publication tests."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import (
    CompleteDiscoverySnapshot,
    ScanCounters,
)
from data_platform.layer1.application.use_cases.queries import ListAssetVersionsV2
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalFileAssetCandidate,
    ChangeType,
    Checksum,
    ChecksumStatus,
    DataAsset,
    FileExternalIdentity,
    FileSourceProperties,
    FileTechnicalObservation,
    MetadataDiff,
    MetadataVersion,
    ObservationStatus,
    PdfProperties,
    ValidationStatus,
    canonicalize_file_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
FIRST_RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CURRENT_VERSION_ID = UUID("33333333-3333-4333-8333-333333333333")
GOLD_V2 = Path("infra/fixtures/pdf/gold-metadata-v2.json")


def _candidate(
    path: str = "reports/annual.pdf",
    *,
    checksum: str = "a" * 64,
    size: int = 599,
    page_count: int = 1,
    title: str = "Annual 2025",
    source_properties: FileSourceProperties | None = None,
) -> CanonicalFileAssetCandidate:
    observation = FileTechnicalObservation(
        identity=FileExternalIdentity(path),
        display_name=path.rsplit("/", 1)[-1],
        extension=".pdf",
        size_bytes=size,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", checksum),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.3", page_count, False, False, title, "Data Team"),
        source_properties=source_properties or FileSourceProperties(last_modified=NOW, etag='"v1"'),
    )
    return canonicalize_file_observations("tenant-a", SOURCE_ID, [observation])[0]


def _existing(
    candidate: CanonicalFileAssetCandidate | None = None,
) -> tuple[DataAsset, MetadataVersion]:
    candidate = candidate or _candidate()
    version = MetadataVersion(
        id=CURRENT_VERSION_ID,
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
        current_metadata_version_id=version.id,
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
    return asset, version


def _run(run_id: UUID) -> OperationRun:
    return OperationRun.queued(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=run_id,
        created_at=NOW + timedelta(minutes=1),
        deadline_at=NOW + timedelta(minutes=3),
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


def _snapshot(
    candidate: CanonicalFileAssetCandidate, run_time: datetime
) -> CompleteDiscoverySnapshot:
    return CompleteDiscoverySnapshot(
        source_type=SourceType.PDF_COLLECTION,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=run_time,
    )


@pytest.mark.integration
def test_unchanged_and_mtime_only_reruns_suppress_new_versions() -> None:
    original = _candidate()
    existing, _ = _existing(original)
    mtime_only = _candidate(
        source_properties=FileSourceProperties(
            last_modified=NOW + timedelta(days=1), etag='"v2"', storage_version_id="v2"
        )
    )
    run_id = UUID("44444444-4444-4444-8444-444444444444")
    run = _run(run_id)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run), mapping._source_model(_source())]
    session.scalars.return_value = (asset_row,)

    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_file_discovery(
        "tenant-a",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(mtime_only, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )

    assert (
        terminal is not None
        and terminal.state is OperationState.SUCCEEDED
        and terminal.result_summary is not None
    )
    assert terminal.result_summary["unchanged_count"] == 1
    assert terminal.result_summary["changed_count"] == 0
    assert asset_row.current_version_number == 1
    assert asset_row.current_metadata_version_id == CURRENT_VERSION_ID
    assert asset_row.last_observed_run_id == run_id
    session.add_all.assert_not_called()


@pytest.mark.integration
def test_same_path_content_change_creates_exactly_one_version_and_diff() -> None:
    original = _candidate()
    changed = _candidate(checksum="b" * 64, size=719, page_count=2, title="Annual 2026")
    existing, current = _existing(original)
    run_id = UUID("55555555-5555-4555-8555-555555555555")
    run = _run(run_id)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [
        mapping._run_model(run),
        mapping._source_model(_source()),
        mapping._metadata_model(current),
    ]
    session.scalars.return_value = (asset_row,)

    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_file_discovery(
        "tenant-a",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=_snapshot(changed, NOW + timedelta(minutes=2)),
        now=NOW + timedelta(minutes=2),
    )

    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["changed_count"] == 1
    assert terminal.result_summary["unchanged_count"] == 0
    assert asset_row.current_version_number == 2
    inserted = mapping._metadata_from_model(session.add_all.call_args.args[0][0])
    assert inserted.version_number == 2
    assert inserted.predecessor_version_id == CURRENT_VERSION_ID
    assert [item.change_type for item in inserted.structured_diff] == [
        ChangeType.CONTENT_CHECKSUM_CHANGED,
        ChangeType.SIZE_CHANGED,
        ChangeType.PAGE_COUNT_CHANGED,
        ChangeType.DOCUMENT_METADATA_CHANGED,
    ]


@pytest.mark.integration
def test_same_checksum_at_different_path_is_a_distinct_added_asset() -> None:
    original = _candidate()
    duplicate = _candidate("duplicates/copy.pdf")
    existing, _ = _existing(original)
    run_id = UUID("66666666-6666-4666-8666-666666666666")
    run = _run(run_id)
    asset_row = mapping._asset_model(existing)
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(run), mapping._source_model(_source())]
    session.scalars.return_value = (asset_row,)
    snapshot = replace(
        _snapshot(original, NOW + timedelta(minutes=2)),
        candidates=(original, duplicate),
        present_identity_fingerprints=frozenset(
            {original.external_identity_fingerprint, duplicate.external_identity_fingerprint}
        ),
        scan_counters=ScanCounters(2, 2, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    )

    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_file_discovery(
        "tenant-a",
        run.id,
        execution_token=run_id,
        expected_row_version=run.row_version,
        snapshot=snapshot,
        now=NOW + timedelta(minutes=2),
    )

    assert terminal is not None and terminal.result_summary is not None
    assert terminal.result_summary["added_count"] == 1
    assert terminal.result_summary["unchanged_count"] == 1
    new_asset_row = session.add_all.call_args_list[0].args[0][0]
    assert new_asset_row.id == duplicate.asset_id
    assert new_asset_row.id != existing.id


@pytest.mark.integration
def test_version_query_orders_newest_first_and_projects_pdf_diff() -> None:
    original = _candidate()
    changed = _candidate(checksum="b" * 64, size=719, page_count=2, title="Annual 2026")
    asset, first = _existing(original)
    second = MetadataVersion(
        id=UUID("77777777-7777-4777-8777-777777777777"),
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        asset_id=asset.id,
        version_number=2,
        fingerprint=changed.fingerprint,
        predecessor_version_id=first.id,
        creating_run_id=UUID("55555555-5555-4555-8555-555555555555"),
        canonical_metadata=changed.metadata,
        structured_diff=(
            MetadataDiff(
                ChangeType.CONTENT_CHECKSUM_CHANGED,
                "checksum",
                {"algorithm": "SHA-256", "value": "a" * 64},
                {"algorithm": "SHA-256", "value": "b" * 64},
            ),
        ),
        observed_at=NOW + timedelta(minutes=2),
        created_at=NOW + timedelta(minutes=2),
    )
    unit = MagicMock()
    unit.get_asset.return_value = asset
    unit.list_versions.return_value = (first, second)
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    context = AccessContext(
        environment_id="test-env",
        tenant_id="tenant-a",
        actor_id="tester",
        correlation_id=FIRST_RUN_ID,
    )

    result = ListAssetVersionsV2(repository).execute(asset.id, context)

    assert [item.version_number for item in result] == [2, 1]
    assert result[0].metadata.metadata_kind == "PDF_DOCUMENT"
    assert result[0].diff[0].change_type == "CONTENT_CHECKSUM_CHANGED"


@pytest.mark.integration
def test_v2_fixture_transition_manifest_matches_changed_bytes() -> None:
    manifest = json.loads(GOLD_V2.read_text(encoding="utf-8"))
    changed = manifest["transition"]["changed_assets"][0]
    before = Path("infra/fixtures/pdf/v1") / changed["relative_path"]
    after = Path("infra/fixtures/pdf/v2") / changed["relative_path"]

    assert hashlib.sha256(before.read_bytes()).hexdigest() == changed["before"]["sha256"]
    assert hashlib.sha256(after.read_bytes()).hexdigest() == changed["after"]["sha256"]
    assert changed["expected_version_number"] == 2
    assert [item["change_type"] for item in changed["expected_diff"]] == [
        "CONTENT_CHECKSUM_CHANGED",
        "SIZE_CHANGED",
        "PAGE_COUNT_CHANGED",
        "DOCUMENT_METADATA_CHANGED",
    ]
