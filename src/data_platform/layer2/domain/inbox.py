"""Parse the public layer1.asset.published envelope."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from data_platform.layer2.domain.event_contract import (
    REQUIRED_EVENT_TYPE,
    REQUIRED_PRODUCER,
    parse_occurred_at,
    validate_published_event_payload,
)


@dataclass(frozen=True, slots=True)
class PublishedAssetEvent:
    event_id: UUID
    event_type: str
    schema_version: str
    occurred_at: datetime
    correlation_id: UUID
    producer: str
    tenant_id: str
    asset_id: UUID
    asset_version: int
    trust_state: str
    catalog_ref: str
    processing_plan_id: UUID
    processing_plan_version: int


def parse_published_event(payload: Mapping[str, object]) -> PublishedAssetEvent:
    validate_published_event_payload(payload)
    return PublishedAssetEvent(
        event_id=UUID(str(payload["event_id"])),
        event_type=REQUIRED_EVENT_TYPE,
        schema_version=str(payload["schema_version"]),
        occurred_at=parse_occurred_at(str(payload["occurred_at"])),
        correlation_id=UUID(str(payload["correlation_id"])),
        producer=REQUIRED_PRODUCER,
        tenant_id=str(payload["tenant_id"]),
        asset_id=UUID(str(payload["asset_id"])),
        asset_version=int(str(payload["asset_version"])),
        trust_state=str(payload["trust_state"]),
        catalog_ref=str(payload["catalog_ref"]),
        processing_plan_id=UUID(str(payload["processing_plan_id"])),
        processing_plan_version=int(str(payload["processing_plan_version"])),
    )
