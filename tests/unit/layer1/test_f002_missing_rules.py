"""Phase 8 unit coverage for safe PDF missing eligibility."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer1.domain.metadata import (
    AssetType,
    DataAsset,
    FileExternalIdentity,
    ObservationStatus,
    ValidationStatus,
    external_identity_fingerprint,
)
from data_platform.layer1.domain.scope import (
    FileDiscoveryScope,
    FileScopeRule,
    ScopeEffect,
)
from data_platform.layer1.infrastructure.db.repository import _is_file_missing_eligible

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
VERSION_ID = UUID("33333333-3333-4333-8333-333333333333")


def _asset(path: str = "reports/annual-report.pdf") -> DataAsset:
    identity = FileExternalIdentity(path)
    return DataAsset(
        id=UUID("44444444-4444-4444-8444-444444444444"),
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint=external_identity_fingerprint(identity),
        display_name="annual-report.pdf",
        asset_type=AssetType.PDF_DOCUMENT,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=VERSION_ID,
        current_version_number=1,
        current_fingerprint="a" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        row_version=1,
        current_validation_status=ValidationStatus.VALID,
        observation_status_run_id=RUN_ID,
        observation_status_changed_at=NOW,
    )


def _scope(*rules: FileScopeRule) -> FileDiscoveryScope:
    return FileDiscoveryScope.create(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        version_number=2,
        rules=rules or (FileScopeRule(ScopeEffect.ALLOW, "**"),),
        created_by="tester",
        created_at=NOW,
    )


def test_active_in_scope_pdf_absent_from_complete_identity_sets_is_missing_eligible() -> None:
    assert _is_file_missing_eligible(
        _asset(),
        _scope(),
        present_identity_fingerprints=frozenset(),
        inconclusive_identity_fingerprints=frozenset(),
    )


def test_present_or_inconclusive_identity_is_never_missing_eligible() -> None:
    asset = _asset()
    for present, inconclusive in (
        (frozenset({asset.external_identity_fingerprint}), frozenset()),
        (frozenset(), frozenset({asset.external_identity_fingerprint})),
    ):
        assert not _is_file_missing_eligible(
            asset,
            _scope(),
            present_identity_fingerprints=present,
            inconclusive_identity_fingerprints=inconclusive,
        )


def test_scope_excluded_or_already_missing_asset_is_not_transitioned_again() -> None:
    asset = _asset()
    excluded = _scope(
        FileScopeRule(ScopeEffect.ALLOW, "**"),
        FileScopeRule(ScopeEffect.DENY, "reports/**"),
    )
    arguments: dict[str, frozenset[str]] = {
        "present_identity_fingerprints": frozenset(),
        "inconclusive_identity_fingerprints": frozenset(),
    }
    assert not _is_file_missing_eligible(asset, excluded, **arguments)
    assert not _is_file_missing_eligible(
        replace(asset, observation_status=ObservationStatus.NOT_OBSERVED),
        _scope(),
        **arguments,
    )
