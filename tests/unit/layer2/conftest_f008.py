"""Shared valid-sql-ready identities for F008 US1 tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2.application.ports.processing_plan_reader import (
    CatalogRefDocument,
    ProcessingPlanDocument,
)
from data_platform.layer2.infrastructure.intake.file_policy import FileIntakePolicy, IntakePolicy

NOW = datetime(2026, 9, 28, 8, 0, tzinfo=UTC)
TENANT = "local-demo"
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PLAN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
EVENT_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION = UUID("33333333-3333-4333-8333-333333333333")
CATALOG_FQN = "ERP_DB.public.tbl_24"
FINGERPRINT = "a" * 64


def intake_policy() -> IntakePolicy:
    return FileIntakePolicy().load()


def valid_published_event(*, asset_type_unused: str | None = None) -> dict[str, object]:
    del asset_type_unused
    return {
        "event_id": str(EVENT_ID),
        "event_type": "layer1.asset.published",
        "schema_version": "1.0",
        "occurred_at": NOW.isoformat(),
        "correlation_id": str(CORRELATION),
        "producer": "data-platform-api",
        "tenant_id": TENANT,
        "asset_id": str(ASSET_ID),
        "asset_version": 1,
        "trust_state": "VERIFIED",
        "catalog_ref": CATALOG_FQN,
        "processing_plan_id": str(PLAN_ID),
        "processing_plan_version": 1,
    }


def valid_plan_document(*, asset_type: str = "TABLE") -> ProcessingPlanDocument:
    return ProcessingPlanDocument(
        processing_plan_id=PLAN_ID,
        processing_plan_version=1,
        schema_version="1.0",
        tenant_id=TENANT,
        asset_id=ASSET_ID,
        asset_version=1,
        asset_type=asset_type,
        trust_state="VERIFIED",
        catalog_ref=CatalogRefDocument(
            external_id="tbl_24",
            catalog_fqn=CATALOG_FQN,
            catalog_kind="TABLE",
            external_version="1",
            etag=None,
        ),
        created_at=NOW,
        correlation_id=CORRELATION,
        plan_fingerprint=FINGERPRINT,
        status="READY",
        source_id=SOURCE_ID,
        source_type="POSTGRESQL",
        raw_reference="postgresql://synthetic",
        recommended_processors=("STRUCTURED_EXTRACTION",),
        pii_summary=(),
        quality_gates=(),
    )
