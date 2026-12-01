"""Safe owner-local serialization for M08 durable metadata envelopes."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from pydantic import TypeAdapter

from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2_processing.m08_quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2_processing.m08_quality_review.domain.publication import (
    DurableReceipt,
    PublicationIntent,
)
from data_platform.layer2_processing.m08_quality_review.domain.records import JsonRecord
from data_platform.layer2_processing.m08_quality_review.domain.retention import RetentionPin
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.rework import ReworkLineage
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet
from data_platform.layer2_processing.m08_quality_review.public.v1 import QualityReportV1

_TYPES: dict[str, TypeAdapter[Any]] = {
    item.__name__: TypeAdapter(item)
    for item in (
        ArtifactManifest,
        DurableReceipt,
        JsonRecord,
        ManifestHead,
        OutcomeEffect,
        PublicationIntent,
        QualityReportV1,
        RetentionPin,
        ReworkLineage,
        ReviewDecision,
        ReviewTask,
        WaitSet,
    )
}


def encode(value: Any) -> bytes:
    adapter = _TYPES.get(type(value).__name__)
    if adapter is None:
        raise TypeError(f"unsupported M08 durable value: {type(value).__name__}")
    body = json.loads(adapter.dump_json(value))
    return json.dumps(
        {"type": type(value).__name__, "body": body}, sort_keys=True, separators=(",", ":")
    ).encode()


def decode(payload: bytes | None) -> Any:
    if payload is None:
        raise ValueError("L2-M08-DURABLE-PAYLOAD-MISSING")
    envelope = json.loads(payload)
    adapter = _TYPES.get(str(envelope.get("type")))
    if adapter is None:
        raise ValueError("L2-M08-DURABLE-TYPE-UNKNOWN")
    return adapter.validate_python(envelope.get("body"))


def values(
    organization_id: str,
    identity: str,
    value: Any,
    *,
    aggregate_id: str | None = None,
    state: str | None = None,
    revision: int | None = None,
    fence: int = 1,
    next_attempt_at: datetime | None = None,
) -> dict[str, object]:
    payload = encode(value)
    return {
        "organization_id": organization_id,
        "identity": identity,
        "aggregate_id": aggregate_id,
        "state": state or str(getattr(value, "state", getattr(value, "lifecycle", "ACTIVE"))),
        "checksum": sha256(payload).hexdigest(),
        "revision": revision if revision is not None else int(getattr(value, "version", 0)),
        "fence": fence,
        "next_attempt_at": next_attempt_at,
        "created_at": datetime.now(UTC),
        "safe_payload": payload,
    }


__all__ = ["JsonRecord", "decode", "encode", "values"]
