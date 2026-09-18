"""Reviewed v2 discovery/run/asset contract coverage for F002 Phase 5."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.api.v2.router import router
from data_platform.layer1.application.use_cases.start_operation import StartOperationResult
from data_platform.layer1.contracts.v2.assets import (
    AssetDetailV2,
    AssetSummaryV2,
    ChecksumV2,
    FileIdentityV2,
    MetadataVersionV2,
    PdfMetadataV2,
    PdfPropertiesV2,
    SourcePropertiesV2,
)
from data_platform.layer1.contracts.v2.operations import OperationRunV2, PdfDiscoveryResultV2
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 16, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
ASSET_ID = UUID("44444444-4444-4444-8444-444444444444")


@pytest.mark.contract
def test_reviewed_discovery_and_asset_paths_expose_filters() -> None:
    app = FastAPI()
    app.include_router(router)
    schema = app.openapi()

    assert (
        schema["paths"]["/api/v2/sources/{source_id}/discoveries"]["post"]["operationId"]
        == "startDiscoveryV2"
    )
    parameters = schema["paths"]["/api/v2/assets"]["get"]["parameters"]
    assert {item["name"] for item in parameters} >= {
        "source_id",
        "asset_type",
        "observation_status",
        "validation_status",
    }
    assert "/api/v2/assets/{asset_id}" in schema["paths"]
    assert "/api/v2/assets/{asset_id}/versions" in schema["paths"]


@pytest.mark.contract
def test_pdf_run_summary_and_asset_provenance_are_closed_contracts() -> None:
    result = PdfDiscoveryResultV2(
        examined_count=13,
        in_scope_count=12,
        candidate_count=11,
        added_count=11,
        unchanged_count=0,
        changed_count=0,
        reactivated_count=0,
        inconclusive_count=0,
        missing_count=0,
        skipped_non_pdf_count=1,
        warning_count=1,
        invalid_count=2,
        failed_item_count=0,
    )
    run = OperationRunV2(
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        operation="discovery",
        state="succeeded",
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        attempts=1,
        created_at=NOW,
        started_at=NOW,
        completed_at=NOW,
        result=result,
    )
    summary = AssetSummaryV2(
        asset_id=ASSET_ID,
        source_id=SOURCE_ID,
        external_identity=FileIdentityV2(relative_path="reports/annual.pdf"),
        asset_type="PDF_DOCUMENT",
        observation_status="ACTIVE",
        validation_status="VALID",
        current_version=1,
        fingerprint="a" * 64,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        observation_status_run_id=RUN_ID,
        observation_status_changed_at=NOW,
    )
    metadata = MetadataVersionV2(
        version_id=UUID("55555555-5555-4555-8555-555555555555"),
        version_number=1,
        fingerprint="a" * 64,
        creating_run_id=RUN_ID,
        observed_at=NOW,
        metadata=PdfMetadataV2(
            identity=FileIdentityV2(relative_path="reports/annual.pdf"),
            display_name="annual.pdf",
            extension=".pdf",
            size_bytes=599,
            declared_media_type="application/pdf",
            detected_media_type="application/pdf",
            checksum=ChecksumV2(status="AVAILABLE", algorithm="SHA-256", value="b" * 64),
            validation_status="VALID",
            pdf=PdfPropertiesV2(
                format_version="1.3",
                page_count=1,
                encrypted=False,
                corrupted=False,
                title="Annual Report",
                author="Data Team",
            ),
            source_properties=SourcePropertiesV2(
                last_modified=NOW,
                etag='"etag"',
                storage_version_id=None,
            ),
        ),
        diff=(),
    )
    detail = AssetDetailV2(
        asset=summary,
        first_seen_at=NOW,
        last_observed_at=NOW,
        metadata=metadata,
        recent_issues=(),
    )

    assert run.result == result
    assert detail.asset.observation_status_run_id == RUN_ID
    assert detail.metadata.creating_run_id == RUN_ID
    with pytest.raises(ValueError):
        AssetSummaryV2.model_validate({**summary.model_dump(), "unexpected": True})


@pytest.mark.contract
def test_discovery_and_asset_endpoints_delegate_filters_and_preserve_provenance() -> None:
    app = FastAPI()
    app.include_router(router)
    context = AccessContext(
        environment_id="test-env",
        tenant_id="tenant-one",
        actor_id="contract-test",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )
    app.dependency_overrides[require_layer1_access] = lambda: context
    queued = OperationRun.queued(
        tenant_id=context.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=context.correlation_id,
        created_at=NOW,
        deadline_at=NOW.replace(minute=2),
        run_id=RUN_ID,
    )
    summary = AssetSummaryV2(
        asset_id=ASSET_ID,
        source_id=SOURCE_ID,
        external_identity=FileIdentityV2(relative_path="reports/annual.pdf"),
        asset_type="PDF_DOCUMENT",
        observation_status="ACTIVE",
        validation_status="VALID",
        current_version=1,
        fingerprint="a" * 64,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        observation_status_run_id=RUN_ID,
        observation_status_changed_at=NOW,
    )
    start = MagicMock()
    start.execute.return_value = StartOperationResult(queued, True)
    listing = MagicMock()
    listing.execute.return_value = (summary,)
    app.state.start_discovery_v2 = start
    app.state.list_assets_v2 = listing
    client = TestClient(app)

    started = client.post(
        f"/api/v2/sources/{SOURCE_ID}/discoveries",
        headers={"Idempotency-Key": "phase5-discovery"},
    )
    listed = client.get(
        "/api/v2/assets",
        params={
            "source_id": str(SOURCE_ID),
            "asset_type": "PDF_DOCUMENT",
            "observation_status": "ACTIVE",
            "validation_status": "VALID",
        },
    )

    assert started.status_code == 202
    assert started.json()["scope_version"] == 1
    assert listed.status_code == 200
    assert listed.json()[0]["last_observed_run_id"] == str(RUN_ID)
    listing.execute.assert_called_once_with(
        context,
        source_id=SOURCE_ID,
        asset_type="PDF_DOCUMENT",
        observation_status="ACTIVE",
        validation_status="VALID",
    )
