"""Publication outbox event. Retry delivery; never recreate catalog or plan."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from data_platform.layer1.domain.publication_states import OutboxState, apply_outbox_transition


@dataclass(frozen=True, slots=True)
class PublicationOutboxEvent:
    event_id: UUID
    event_type: str
    tenant_id: str
    publication_id: UUID
    payload: Mapping[str, object]
    correlation_id: UUID
    occurred_at: datetime
    state: OutboxState
    schema_version: str

    def claim(self) -> PublicationOutboxEvent:
        return replace(self, state=apply_outbox_transition(self.state, OutboxState.CLAIMED))

    def mark_sent(self) -> PublicationOutboxEvent:
        return replace(self, state=apply_outbox_transition(self.state, OutboxState.SENT))

    def mark_failed(self) -> PublicationOutboxEvent:
        return replace(self, state=apply_outbox_transition(self.state, OutboxState.FAILED))
