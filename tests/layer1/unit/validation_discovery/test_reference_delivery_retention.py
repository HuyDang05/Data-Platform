from datetime import datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.validation_discovery.domain.delivery import (
    DeliveryIdentity,
    InboxDecision,
    inbox_decision,
    outbox_dedupe_key,
)
from data_platform.layer1.validation_discovery.domain.retention import (
    RetainedRecord,
    RetentionClass,
    cleanup_batch,
)


@pytest.mark.unit
def test_delivery_dedupe_and_retention_boundaries(now: datetime) -> None:
    event = DeliveryIdentity(UUID(int=1), UUID(int=2), 2, "event", "a" * 64)
    assert (
        inbox_decision(event, seen_message_ids=set(), last_aggregate_version=1)
        is InboxDecision.APPLY
    )
    assert (
        inbox_decision(event, seen_message_ids={UUID(int=1)}, last_aggregate_version=1)
        is InboxDecision.DUPLICATE
    )
    assert (
        inbox_decision(event, seen_message_ids=set(), last_aggregate_version=2)
        is InboxDecision.STALE
    )
    assert outbox_dedupe_key(event) == (UUID(int=2), 2, "event")
    records = [
        RetainedRecord(UUID(int=3), RetentionClass.DETAIL_90_DAYS, now - timedelta(days=90)),
        RetainedRecord(UUID(int=4), RetentionClass.LIFETIME, now - timedelta(days=1000)),
    ]
    assert cleanup_batch(records, now=now, limit=10) == (UUID(int=3),)
    with pytest.raises(ValueError):
        cleanup_batch(records, now=now, limit=0)
