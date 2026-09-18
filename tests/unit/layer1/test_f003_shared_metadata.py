"""Shared capability identity, fingerprint, issue and snapshot foundations."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.connector import (
    CompleteDiscoverySnapshot,
    ScanCounters,
)
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    IssueSubject,
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    canonical_f003_fingerprint,
    canonicalize_capability_metadata,
    stable_asset_id,
)
from data_platform.layer1.domain.source import SourceType

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)


@pytest.mark.unit
def test_capability_identity_namespaces_do_not_collide() -> None:
    operation = ApiOperationIdentity("GET", "/customers/{id}")
    resource = McpResourceIdentity(McpResourceKind.RESOURCE, "crm://customers/{id}")
    template = McpResourceIdentity(McpResourceKind.TEMPLATE, "crm://customers/{id}")
    tool = McpToolIdentity("search_customer")

    identities = (operation, resource, template, tool)
    assert len({stable_asset_id("tenant-one", SOURCE_ID, item) for item in identities}) == 4


@pytest.mark.unit
def test_f003_fingerprint_is_jcs_stable_and_versioned() -> None:
    first = {"tags": ["customer", "returns"], "schema": {"type": "string", "minLength": 1}}
    reordered = {"schema": {"minLength": 1, "type": "string"}, "tags": ["customer", "returns"]}

    assert canonical_f003_fingerprint(first) == canonical_f003_fingerprint(reordered)
    assert canonical_f003_fingerprint(first).algorithm == "sha256-jcs-f003-v1"
    assert len(canonical_f003_fingerprint(first).value) == 64


@pytest.mark.unit
def test_generic_issue_subject_is_safe_and_deterministic() -> None:
    subject = IssueSubject.create("API_OPERATION", "GET /customers/{id}", "#/paths/~1customers")

    assert subject.kind == "API_OPERATION"
    assert subject.reference == "GET /customers/{id}"
    assert len(subject.fingerprint) == 64
    with pytest.raises(ValueError):
        IssueSubject.create("API_OPERATION", "https://user:secret@example.test")


@pytest.mark.unit
def test_complete_capability_snapshot_accepts_generic_candidate_and_rejects_incomplete() -> None:
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.API_OPERATION,
        identity=ApiOperationIdentity("GET", "/customers/{id}"),
        display_name="GET /customers/{id}",
        metadata={"operation_id": None, "deprecated": False},
        provenance={"raw_metadata_ref": "fixture://f003/openapi/v1/openapi.yaml"},
    )
    candidate = canonicalize_capability_metadata("tenant-one", SOURCE_ID, metadata)
    counters = ScanCounters(
        examined_count=1,
        in_scope_count=1,
        candidate_count=1,
        added_count=1,
        unchanged_count=0,
        changed_count=0,
        reactivated_count=0,
        inconclusive_count=0,
        missing_count=0,
        skipped_non_pdf_count=0,
        warning_count=0,
        invalid_count=0,
        failed_item_count=0,
    )

    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.REST_API,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=counters,
        completed_at=NOW,
        profile="3.1.1",
        raw_snapshot_ref="fixture://f003/openapi/v1",
    )

    assert snapshot.profile == "3.1.1"
    assert snapshot.raw_snapshot_ref == "fixture://f003/openapi/v1"
    with pytest.raises(ValueError, match="complete"):
        CompleteDiscoverySnapshot(
            source_type=SourceType.REST_API,
            configuration_version=1,
            scope_version=1,
            candidates=(),
            issues=(),
            present_identity_fingerprints=frozenset(),
            inconclusive_identity_fingerprints=frozenset(),
            scan_counters=counters,
            completed_at=NOW,
            is_complete=False,
        )
