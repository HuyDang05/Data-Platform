"""Phase 2 PDF domain, registry, and persistence-mapper foundations."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer1.application.ports.connector import (
    CompleteDiscoverySnapshot,
    ConnectorRegistry,
    ScanCounters,
)
from data_platform.layer1.application.ports.credentials import (
    CredentialResolverRegistry,
    ResolvedObjectStoreCredential,
)
from data_platform.layer1.contracts.errors import ConnectorNotRegisteredError
from data_platform.layer1.contracts.v2.common import PageInfo, PageRequest, V2ErrorEnvelope
from data_platform.layer1.domain.metadata import (
    AssetIssue,
    CanonicalFileMetadata,
    Checksum,
    ChecksumStatus,
    FileExternalIdentity,
    FileSourceProperties,
    IssueCode,
    IssueSeverity,
    PdfProperties,
    ValidationStatus,
    stable_asset_id,
)
from data_platform.layer1.domain.scope import (
    CandidateType,
    FileDiscoveryScope,
    FileScopeRule,
    ScopeEffect,
)
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    SourceType,
)
from data_platform.layer1.infrastructure.db.repository import (
    _canonical_dict,
    _canonical_metadata,
    _configuration_from_model,
    _configuration_model,
    _issue_from_model,
    _issue_model,
    _scope_from_model,
    _scope_model,
)

NOW = datetime(2026, 9, 15, 3, 4, 5, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _configuration() -> FileCollectionConfiguration:
    return FileCollectionConfiguration.create(
        tenant_id="tenant-one",
        source_id=SOURCE_ID,
        version_number=1,
        endpoint_origin="HTTPS://Storage.Example.test:443/",
        bucket="docs",
        root_prefix="manuals",
        region="local",
        addressing_style=AddressingStyle.PATH,
        credential_ref="env://pdf-credentials",
        created_by="tester",
        created_at=NOW,
    )


@pytest.mark.unit
def test_file_configuration_normalizes_location_without_resolved_credentials() -> None:
    configuration = _configuration()

    assert configuration.endpoint_origin == "https://storage.example.test"
    assert configuration.root_prefix == "manuals/"
    assert "secret" not in repr(configuration).lower()
    assert _configuration_from_model(_configuration_model(configuration)) == configuration


@pytest.mark.unit
def test_file_scope_is_exact_case_sensitive_and_deny_wins() -> None:
    scope = FileDiscoveryScope.create(
        tenant_id="tenant-one",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(
            FileScopeRule(ScopeEffect.ALLOW, "**/*.pdf"),
            FileScopeRule(ScopeEffect.DENY, "private/*.pdf"),
        ),
        created_by="tester",
        created_at=NOW,
    )

    assert scope.includes("public/Guide.pdf", CandidateType.PDF)
    assert not scope.includes("private/Guide.pdf", CandidateType.PDF)
    assert not scope.includes("public/Guide.PDF", CandidateType.PDF)
    assert _scope_from_model(_scope_model(scope)) == scope


@pytest.mark.unit
def test_file_identity_metadata_and_issue_round_trip_without_provider_details() -> None:
    identity = FileExternalIdentity("public/Guide.pdf")
    metadata = CanonicalFileMetadata(
        identity=identity,
        display_name="Guide.pdf",
        extension="pdf",
        size_bytes=42,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.7", 2, False, False, "Guide", None),
        source_properties=FileSourceProperties(NOW, '"etag"', "version-1"),
    )
    issue = AssetIssue(
        id=uuid4(),
        tenant_id="tenant-one",
        source_id=SOURCE_ID,
        run_id=uuid4(),
        asset_id=stable_asset_id("tenant-one", SOURCE_ID, identity),
        metadata_version_id=None,
        canonical_path=identity.relative_path,
        path_fingerprint="b" * 64,
        code=IssueCode.MIME_MISMATCH,
        severity=IssueSeverity.WARNING,
        safe_message="Declared and detected media types differ",
        retryable=None,
        occurred_at=NOW,
    )

    assert _canonical_metadata(_canonical_dict(metadata)) == metadata
    assert _issue_from_model(_issue_model(issue)) == issue
    assert stable_asset_id("tenant-one", SOURCE_ID, identity) != stable_asset_id(
        "tenant-one", SOURCE_ID, FileExternalIdentity("public/guide.pdf")
    )


class _ObjectStoreResolver:
    def resolve(self, credential_ref: str) -> ResolvedObjectStoreCredential:
        assert credential_ref == "env://pdf-credentials"
        return ResolvedObjectStoreCredential("access", "secret")


@pytest.mark.unit
def test_source_type_registries_dispatch_and_fail_closed() -> None:
    connector = object()
    connectors = ConnectorRegistry({SourceType.PDF_COLLECTION: lambda: connector})
    credentials = CredentialResolverRegistry({SourceType.PDF_COLLECTION: _ObjectStoreResolver()})

    assert connectors.resolve(SourceType.PDF_COLLECTION) is connector
    assert isinstance(
        credentials.resolve(SourceType.PDF_COLLECTION, "env://pdf-credentials"),
        ResolvedObjectStoreCredential,
    )
    with pytest.raises(ConnectorNotRegisteredError):
        connectors.resolve(SourceType.POSTGRESQL)


@pytest.mark.unit
def test_complete_snapshot_requires_consistent_identity_and_counter_evidence() -> None:
    counters = ScanCounters(
        examined_count=1,
        in_scope_count=1,
        candidate_count=1,
        added_count=0,
        unchanged_count=0,
        changed_count=0,
        reactivated_count=0,
        inconclusive_count=1,
        missing_count=0,
        skipped_non_pdf_count=0,
        warning_count=1,
        invalid_count=0,
        failed_item_count=0,
    )
    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.PDF_COLLECTION,
        configuration_version=1,
        scope_version=1,
        candidates=(),
        issues=(),
        present_identity_fingerprints=frozenset({"a" * 64}),
        inconclusive_identity_fingerprints=frozenset({"a" * 64}),
        scan_counters=counters,
        completed_at=NOW,
    )

    assert snapshot.inconclusive_identity_fingerprints <= snapshot.present_identity_fingerprints
    with pytest.raises(ValueError):
        CompleteDiscoverySnapshot(
            source_type=SourceType.PDF_COLLECTION,
            configuration_version=1,
            scope_version=1,
            candidates=(),
            issues=(),
            present_identity_fingerprints=frozenset(),
            inconclusive_identity_fingerprints=frozenset({"a" * 64}),
            scan_counters=counters,
            completed_at=NOW,
        )


@pytest.mark.unit
def test_v2_common_contracts_are_closed_and_versioned() -> None:
    request = PageRequest(limit=25)
    page = PageInfo(next_cursor="opaque-cursor")
    error = V2ErrorEnvelope(
        code="CONNECTOR_NOT_REGISTERED",
        message="Source connector is not available",
        retryable=False,
        timestamp=NOW,
        correlation_id=uuid4(),
        details={"source_type": "PDF_COLLECTION"},
    )

    assert request.cursor is None and page.next_cursor == "opaque-cursor"
    assert error.schema_version == "2.0"
    with pytest.raises(ValidationError):
        PageRequest.model_validate({"limit": 25, "unexpected": True})
