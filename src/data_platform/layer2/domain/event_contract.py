"""Strict layer1.asset.published v1.0 envelope rules."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.safety import assert_no_forbidden_keys

ALLOWED_EVENT_KEYS = frozenset(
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
SUPPORTED_EVENT_SCHEMA = "1.0"
REQUIRED_PRODUCER = "data-platform-api"
REQUIRED_EVENT_TYPE = "layer1.asset.published"


def validate_published_event_payload(payload: Mapping[str, object]) -> None:
    assert_no_forbidden_keys(payload)
    extra = set(payload) - ALLOWED_EVENT_KEYS
    if extra:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event contains unsupported fields",
        )
    missing = ALLOWED_EVENT_KEYS - set(payload)
    if missing:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event is missing required fields",
        )
    if str(payload["schema_version"]) != SUPPORTED_EVENT_SCHEMA:
        raise Layer2Error(
            Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED,
            "Published event schema_version is not supported",
        )
    if str(payload["event_type"]) != REQUIRED_EVENT_TYPE:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Event type is not layer1.asset.published",
        )
    if str(payload["producer"]) != REQUIRED_PRODUCER:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Published event producer is invalid",
        )
    parse_occurred_at(str(payload["occurred_at"]))


def parse_occurred_at(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "occurred_at must be timezone-aware",
        )
    return parsed.astimezone(UTC)
