"""Atomic initial PDF publication and query projection integration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.contracts.v2.assets import asset_summary_v2, metadata_version_v2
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
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork

NOW = datetime(2026, 9, 16, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


@pytest.mark.integration
def test_initial_snapshot_is_published_atomically_with_exact_provenance() -> None:
    observation = FileTechnicalObservation(
        identity=FileExternalIdentity("reports/annual.pdf"),
        display_name="annual.pdf",
        extension=".pdf",
        size_bytes=12,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.7", 2, False, False, "Annual", "Data Team"),
        source_properties=FileSourceProperties(last_modified=NOW, etag='"etag"'),
    )
    candidate = canonicalize_file_observations(
        "synthetic-tenant", SOURCE_ID, [observation]
    )[0]
    queued = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    run = queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.PDF_COLLECTION,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=NOW + timedelta(seconds=2),
    )
    source = RegisteredSource.register(
        tenant_id=run.tenant_id,
        name="PDF Demo",
        endpoint_fingerprint="b" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )
    run_row = mapping._run_model(run)
    source_row = mapping._source_model(source)
    session = MagicMock()
    session.scalar.side_effect = [run_row, source_row]
    session.scalars.return_value = ()
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    terminal = unit.publish_file_discovery(
        run.tenant_id,
        run.id,
        execution_token=RUN_ID,
        expected_row_version=run.row_version,
        snapshot=snapshot,
        now=NOW + timedelta(seconds=2),
    )

    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary == {
        "result_type": "PDF_DISCOVERY",
        "examined_count": 1,
        "in_scope_count": 1,
        "candidate_count": 1,
        "added_count": 1,
        "unchanged_count": 0,
        "changed_count": 0,
        "reactivated_count": 0,
        "inconclusive_count": 0,
        "missing_count": 0,
        "skipped_non_pdf_count": 0,
        "warning_count": 0,
        "invalid_count": 0,
        "failed_item_count": 0,
    }
    asset_row = session.add_all.call_args_list[0].args[0][0]
    version_row = session.add_all.call_args_list[1].args[0][0]
    asset = mapping._asset_from_model(asset_row)
    version = mapping._metadata_from_model(version_row)
    assert asset.last_observed_run_id == RUN_ID
    assert asset.current_validation_status is ValidationStatus.VALID
    assert version.creating_run_id == RUN_ID
    assert version.version_number == 1
    assert asset_summary_v2(asset).external_identity.relative_path == "reports/annual.pdf"  # type: ignore[union-attr]
    assert metadata_version_v2(version).metadata.metadata_kind == "PDF_DOCUMENT"
    assert source_row.latest_discovery_run_id == RUN_ID
