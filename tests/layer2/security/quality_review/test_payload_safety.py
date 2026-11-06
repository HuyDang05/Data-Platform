from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer2.quality_review.domain.decisions import ReviewDecision
from data_platform.layer2.quality_review.infrastructure.audit import safe_audit
from data_platform.layer2.quality_review.infrastructure.messaging.serialization import (
    serialize_event,
)
from data_platform.layer2.quality_review.public.v1.events import M08EventEnvelopeV1

pytestmark = pytest.mark.security


def test_event_is_reference_only_and_bounded() -> None:
    event = M08EventEnvelopeV1(
        event_id=UUID("00000000-0000-0000-0000-000000000008"),
        event_type="layer2.quality.evaluated.v1",
        organization_id="org",
        aggregate_id="report",
        aggregate_version=1,
        occurred_at=datetime(2026, 11, 6, tzinfo=UTC),
        correlation_id="correlation",
        causation_id="causation",
        payload_ref="quality-report://report/1",
        payload_checksum="0" * 64,
    )
    payload = serialize_event(event)
    assert len(payload) < 65536
    assert b"vector" not in payload and b"secret" not in payload


@pytest.mark.parametrize("key", ["body", "vector", "secret", "credential", "pii", "raw_payload"])
def test_audit_rejects_sensitive_payload_classes(key: str) -> None:
    with pytest.raises(ValueError):
        safe_audit("review", "target", "VALID", {key: "forbidden"})


def test_patch_cannot_mutate_identity_provenance_acl_or_checksums() -> None:
    for path in ("/id", "/provenance/source", "/acl/readers", "/checksum"):
        with pytest.raises(ValueError):
            ReviewDecision(
                "decision",
                "task",
                "EDIT",
                "FIX",
                "hash",
                "actor",
                ({"op": "replace", "path": path, "value": "forbidden"},),
            )
