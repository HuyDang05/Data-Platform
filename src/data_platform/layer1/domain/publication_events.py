"""Reference-only publication outbox envelopes. No credentials or samples."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer1.domain.catalog_projection import assert_no_secret_keys


def catalog_publication_succeeded_event(
    *,
    tenant_id: str,
    publication_id: UUID,
    asset_id: UUID,
    asset_version: int,
    external_id: str,
    catalog_ref: str,
    desired_version: int,
    external_version: str,
    correlation_id: UUID,
    occurred_at: datetime,
    event_id: UUID | None = None,
) -> dict[str, Any]:
    payload = {
        "schema_version": "7.0",
        "producer": "data-platform-api",
        "event_id": str(event_id or uuid4()),
        "event_type": "catalog.publication_succeeded",
        "publication_id": str(publication_id),
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "external_id": external_id,
        "catalog_ref": catalog_ref,
        "desired_version": desired_version,
        "external_version": external_version,
        "result": "SUCCEEDED",
        "occurred_at": occurred_at.isoformat(),
        "correlation_id": str(correlation_id),
        "tenant_id": tenant_id,
    }
    assert_no_secret_keys(payload)
    return payload


def asset_published_event(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    trust_state: str,
    catalog_ref: str,
    processing_plan_id: UUID,
    processing_plan_version: int,
    correlation_id: UUID,
    occurred_at: datetime,
    event_id: UUID | None = None,
) -> dict[str, Any]:
    payload = {
        "event_id": str(event_id or uuid4()),
        "event_type": "layer1.asset.published",
        "schema_version": "1.0",
        "occurred_at": occurred_at.isoformat(),
        "correlation_id": str(correlation_id),
        "producer": "data-platform-api",
        "tenant_id": tenant_id,
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "trust_state": trust_state,
        "catalog_ref": catalog_ref,
        "processing_plan_id": str(processing_plan_id),
        "processing_plan_version": processing_plan_version,
    }
    assert_no_secret_keys(payload)
    return payload
