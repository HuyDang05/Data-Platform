"""Transactional publication outbox port. Payloads stay reference-only."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import OutboxState


class PublicationOutboxSink(Protocol):
    def deliver(self, event_type: str, payload: Mapping[str, object]) -> None: ...


class PublicationOutbox(Protocol):
    def append(
        self,
        *,
        event_type: str,
        tenant_id: str,
        publication_id: UUID,
        payload: Mapping[str, object],
        correlation_id: UUID,
        occurred_at: datetime,
    ) -> None: ...

    def list_publication_outbox(
        self,
        tenant_id: str,
        publication_id: UUID,
        *,
        states: Sequence[OutboxState] | None = None,
    ) -> Sequence[PublicationOutboxEvent]: ...

    def claim_publication_outbox(self, event_id: UUID) -> PublicationOutboxEvent: ...

    def mark_publication_outbox_sent(self, event_id: UUID) -> PublicationOutboxEvent: ...

    def mark_publication_outbox_failed(self, event_id: UUID) -> PublicationOutboxEvent: ...
