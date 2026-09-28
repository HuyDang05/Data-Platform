"""Parse the public layer1.asset.published envelope."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode

_ALLOWED_KEYS = frozenset(
    {
        "event_id",
        "event_type",
        "schema_version",
        "occurred_at",
        "correlation_id",
        "producer",
        "tenant_id",
        "asset_id",
        "asset_version",
        "trust_state",
        "catalog_ref",
        "processing_plan_id",
        "processing_plan_version",
    }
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
    extra = set(payload) - _ALLOWED_KEYS
    if extra:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event contains unsupported fields",
        )
    missing = _ALLOWED_KEYS - set(payload)
    if missing:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event is missing required fields",
        )
    schema_version = str(payload["schema_version"])
    if schema_version != "1.0":
        raise Layer2Error(
            Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED,
            "Published event schema_version is not supported",
        )
    if str(payload["event_type"]) != "layer1.asset.published":
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Event type is not layer1.asset.published",
        )
    if str(payload["producer"]) != "data-platform-api":
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event producer is invalid",
        )
    occurred_at = _parse_utc(str(payload["occurred_at"]))
    return PublishedAssetEvent(
        event_id=UUID(str(payload["event_id"])),
        event_type="layer1.asset.published",
        schema_version=schema_version,
        occurred_at=occurred_at,
        correlation_id=UUID(str(payload["correlation_id"])),
        producer="data-platform-api",
        tenant_id=str(payload["tenant_id"]),
        asset_id=UUID(str(payload["asset_id"])),
        asset_version=int(payload["asset_version"]),
        trust_state=str(payload["trust_state"]),
        catalog_ref=str(payload["catalog_ref"]),
        processing_plan_id=UUID(str(payload["processing_plan_id"])),
        processing_plan_version=int(payload["processing_plan_version"]),
    )


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "occurred_at must be timezone-aware",
        )
    return parsed.astimezone(UTC)
