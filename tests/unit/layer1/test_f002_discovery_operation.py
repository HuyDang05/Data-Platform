"""Phase 5 PDF discovery orchestration tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import FileDiscoveryScan
from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.application.use_cases.execute_operation import ExecuteFileDiscovery
from data_platform.layer1.domain.metadata import (
    Checksum,
    ChecksumStatus,
    FileExternalIdentity,
    FileSourceProperties,
    FileTechnicalObservation,
    PdfProperties,
    ValidationStatus,
    canonicalize_file_observations,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


@pytest.mark.unit
def test_pdf_discovery_builds_complete_snapshot_and_publishes_once() -> None:
    configuration = FileCollectionConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        endpoint_origin="http://minio:9000",
        bucket="documents",
        root_prefix="root/",
        region=None,
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="tester",
        created_at=NOW,
    )
    scope = FileDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(FileScopeRule(ScopeEffect.ALLOW, "**"),),
        created_by="tester",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="PDF Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )
    run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    ).start(execution_token=RUN_ID, now=NOW)
    observation = FileTechnicalObservation(
        identity=FileExternalIdentity("report.pdf"),
        display_name="report.pdf",
        extension=".pdf",
        size_bytes=10,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.7", 1, False, False),
        source_properties=FileSourceProperties(etag='"etag"'),
    )
    scan = FileDiscoveryScan((observation,), 2, 2, 1, 0, 0)
    unit = MagicMock()
    unit.get_source.return_value = source
    unit.get_configuration.return_value = configuration
    unit.get_scope.return_value = scope
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    resolver = MagicMock()
    resolver.resolve.return_value = ResolvedObjectStoreCredential("key", "secret")
    connector = MagicMock()
    connector.collect_metadata.return_value = scan
    unit.publish_file_discovery.side_effect = lambda *_args, **kwargs: run.succeed(
        {"result_type": "PDF_DISCOVERY", "candidate_count": 1},
        now=kwargs["now"],
    )
    use_case = ExecuteFileDiscovery(
        cast(CatalogRepository, repository), resolver, connector, FixedClock(NOW)
    )

    outcome = use_case.execute(run, execution_token=RUN_ID)

    assert outcome.status == "succeeded"
    snapshot = unit.publish_file_discovery.call_args.kwargs["snapshot"]
    assert snapshot.configuration_version == 1 and snapshot.scope_version == 1
    assert snapshot.scan_counters.candidate_count == 1
    assert snapshot.scan_counters.added_count == 1
    assert snapshot.scan_counters.skipped_non_pdf_count == 1
    assert snapshot.candidates[0].metadata.identity.relative_path == "report.pdf"


@pytest.mark.unit
def test_file_fingerprint_excludes_identity_and_storage_provenance() -> None:
    observation = FileTechnicalObservation(
        identity=FileExternalIdentity("folder/original.pdf"),
        display_name="original.pdf",
        extension=".pdf",
        size_bytes=10,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.7", 1, False, False),
        source_properties=FileSourceProperties(last_modified=NOW, etag='"first"'),
    )
    moved = replace(
        observation,
        identity=FileExternalIdentity("renamed.PDF"),
        display_name="renamed.PDF",
        extension=".PDF",
        source_properties=FileSourceProperties(
            last_modified=NOW + timedelta(seconds=1),
            etag='"second"',
            storage_version_id="v2",
        ),
    )

    original_candidate = canonicalize_file_observations(
        "synthetic-tenant", SOURCE_ID, [observation]
    )[0]
    moved_candidate = canonicalize_file_observations(
        "synthetic-tenant", SOURCE_ID, [moved]
    )[0]

    assert original_candidate.asset_id != moved_candidate.asset_id
    assert original_candidate.external_identity_fingerprint != (
        moved_candidate.external_identity_fingerprint
    )
    assert original_candidate.fingerprint == moved_candidate.fingerprint
