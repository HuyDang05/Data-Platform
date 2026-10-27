from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer2.document_extraction.infrastructure.messaging import (
    OutboxClaim,
    OutboxDispatcher,
)
from data_platform.layer2.document_extraction.ports import StatusIntent


@pytest.mark.integration
def test_outbox_ack_abandon_and_body_free_identity() -> None:
    intent = StatusIntent(
        "acme", uuid4(), uuid4(), b'{"state":"SUCCEEDED"}', "a" * 64, datetime.now(UTC)
    )
    claim = OutboxClaim("acme", intent.status_id, intent)

    class Claims:
        acknowledged = 0
        abandoned = 0

        def claim(self, limit: int) -> tuple[OutboxClaim, ...]:
            return (claim,)

        def acknowledge(self, organization_id: str, status_id: object) -> None:
            self.acknowledged += 1

        def abandon(self, organization_id: str, status_id: object) -> None:
            self.abandoned += 1

    class Publisher:
        def publish(self, value: StatusIntent) -> None:
            assert b"document_body" not in value.payload

    claims = Claims()
    assert OutboxDispatcher(claims, Publisher()).dispatch() == 1
    assert claims.acknowledged == 1 and claims.abandoned == 0
