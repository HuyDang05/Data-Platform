from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2.quality_review.domain.publication import PublicationIntent
from data_platform.layer2.quality_review.infrastructure.db.messaging_repositories import (
    InMemoryMessagingRepository,
    OutboxRecord,
)
from data_platform.layer2.quality_review.infrastructure.messaging.dispatcher import OutboxDispatcher
from data_platform.layer2.quality_review.infrastructure.recovery import retry_publication

pytestmark = pytest.mark.integration


def test_same_key_retry_is_bounded_and_outbox_redelivery_keeps_event_identity() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    intent = PublicationIntent("key", "manifest", "checksum", 0, now + timedelta(minutes=1))
    retried = retry_publication(intent, now)
    assert retried.publication_key == intent.publication_key and retried.attempts == 1
    repository = InMemoryMessagingRepository()
    record = OutboxRecord("event", "manifest", "published", "ref")
    repository.add_outbox(record)
    dispatcher = OutboxDispatcher(repository)
    assert dispatcher.dispatch(record) == dispatcher.dispatch(record) == "event"
    assert dispatcher.delivered == {"event"}
