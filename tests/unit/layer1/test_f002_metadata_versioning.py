"""Phase 7 canonical PDF fingerprint and deterministic diff tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    ChangeType,
    Checksum,
    ChecksumStatus,
    FileExternalIdentity,
    FileSourceProperties,
    FileTechnicalObservation,
    PdfProperties,
    ValidationStatus,
    canonicalize_file_observations,
    diff_canonical_file_metadata,
)

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _observation(path: str = "reports/annual.pdf") -> FileTechnicalObservation:
    return FileTechnicalObservation(
        identity=FileExternalIdentity(path),
        display_name=path.rsplit("/", 1)[-1],
        extension=".pdf",
        size_bytes=599,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.3", 1, False, False, "Annual 2025", "Data Team"),
        source_properties=FileSourceProperties(
            last_modified=NOW,
            etag='"etag-v1"',
            storage_version_id="v1",
        ),
    )


@pytest.mark.unit
def test_fingerprint_excludes_path_and_volatile_source_properties() -> None:
    original = _observation()
    provenance_only = replace(
        original,
        source_properties=FileSourceProperties(
            last_modified=NOW + timedelta(days=1),
            etag='"etag-v2"',
            storage_version_id="v2",
        ),
    )
    duplicate_path = replace(
        provenance_only,
        identity=FileExternalIdentity("duplicates/copy.pdf"),
        display_name="copy.pdf",
    )

    original_candidate = canonicalize_file_observations(
        "tenant-a", SOURCE_ID, [original]
    )[0]
    provenance_candidate = canonicalize_file_observations(
        "tenant-a", SOURCE_ID, [provenance_only]
    )[0]
    duplicate = canonicalize_file_observations("tenant-a", SOURCE_ID, [duplicate_path])[0]

    assert original_candidate.fingerprint == provenance_candidate.fingerprint
    assert original_candidate.asset_id == provenance_candidate.asset_id
    assert duplicate.fingerprint == original_candidate.fingerprint
    assert duplicate.asset_id != original_candidate.asset_id


@pytest.mark.unit
def test_content_change_produces_stable_ordered_pdf_diff() -> None:
    before = canonicalize_file_observations("tenant-a", SOURCE_ID, [_observation()])[0]
    changed = replace(
        _observation(),
        size_bytes=719,
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "b" * 64),
        pdf=PdfProperties("1.4", 2, True, False, "Annual 2026", "Data Team"),
    )
    after = canonicalize_file_observations("tenant-a", SOURCE_ID, [changed])[0]

    first = diff_canonical_file_metadata(before.metadata, after.metadata)
    second = diff_canonical_file_metadata(before.metadata, after.metadata)

    assert first == second
    assert [item.change_type for item in first] == [
        ChangeType.CONTENT_CHECKSUM_CHANGED,
        ChangeType.SIZE_CHANGED,
        ChangeType.PDF_VERSION_CHANGED,
        ChangeType.PAGE_COUNT_CHANGED,
        ChangeType.ENCRYPTION_STATUS_CHANGED,
        ChangeType.DOCUMENT_METADATA_CHANGED,
    ]
    assert first[0].subject == "checksum"
    assert first[-1].after == {"title": "Annual 2026", "author": "Data Team"}


@pytest.mark.unit
def test_diff_rejects_different_paths_and_ignores_provenance_only_change() -> None:
    before = canonicalize_file_observations("tenant-a", SOURCE_ID, [_observation()])[0]
    mtime_only = canonicalize_file_observations(
        "tenant-a",
        SOURCE_ID,
        [
            replace(
                _observation(),
                source_properties=FileSourceProperties(
                    last_modified=NOW + timedelta(seconds=1), etag='"new"'
                ),
            )
        ],
    )[0]
    other_path = canonicalize_file_observations(
        "tenant-a", SOURCE_ID, [_observation("other.pdf")]
    )[0]

    assert before.fingerprint == mtime_only.fingerprint
    assert diff_canonical_file_metadata(before.metadata, mtime_only.metadata) == ()
    with pytest.raises(ValueError, match="same external identity"):
        diff_canonical_file_metadata(before.metadata, other_path.metadata)
