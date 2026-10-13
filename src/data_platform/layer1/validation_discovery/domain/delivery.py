"""Inbox/outbox deduplication and aggregate ordering."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class InboxDecision(StrEnum):
    APPLY = "APPLY"
    DUPLICATE = "DUPLICATE"
    STALE = "STALE"


@dataclass(frozen=True, slots=True)
class DeliveryIdentity:
    message_id: UUID
    aggregate_id: UUID
    aggregate_version: int
    event_type: str
    payload_hash: str


def inbox_decision(
    incoming: DeliveryIdentity,
    *,
    seen_message_ids: set[UUID],
    last_aggregate_version: int | None,
) -> InboxDecision:
    if incoming.message_id in seen_message_ids:
        return InboxDecision.DUPLICATE
    if last_aggregate_version is not None and incoming.aggregate_version <= last_aggregate_version:
        return InboxDecision.STALE
    return InboxDecision.APPLY


def outbox_dedupe_key(event: DeliveryIdentity) -> tuple[UUID, int, str]:
    return event.aggregate_id, event.aggregate_version, event.event_type
