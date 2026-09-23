"""Publication status transitions. SUCCEEDED never returns to PUBLISHING."""

from __future__ import annotations

from enum import StrEnum


class PublicationStatus(StrEnum):
    PENDING = "PENDING"
    PUBLISHING = "PUBLISHING"
    SUCCEEDED = "SUCCEEDED"
    RETRYING = "RETRYING"
    FAILED = "FAILED"
    CONFLICT = "CONFLICT"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"


class OutboxState(StrEnum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    SENT = "SENT"
    FAILED = "FAILED"
    DEAD_LETTER = "DEAD_LETTER"


class ProcessingPlanStatus(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"
    SUPERSEDED = "SUPERSEDED"
    BLOCKED = "BLOCKED"
    STALE = "STALE"


class CatalogTrustState(StrEnum):
    PROVISIONAL = "PROVISIONAL"
    VERIFIED = "VERIFIED"
    STALE = "STALE"
    REJECTED = "REJECTED"
    DEPRECATED = "DEPRECATED"


TERMINAL_FOR_EVENT = frozenset({PublicationStatus.SUCCEEDED})

_TRANSITIONS: dict[PublicationStatus, frozenset[PublicationStatus]] = {
    PublicationStatus.PENDING: frozenset({PublicationStatus.PUBLISHING}),
    PublicationStatus.PUBLISHING: frozenset(
        {
            PublicationStatus.SUCCEEDED,
            PublicationStatus.RETRYING,
            PublicationStatus.FAILED,
            PublicationStatus.CONFLICT,
            PublicationStatus.RECONCILIATION_REQUIRED,
        }
    ),
    PublicationStatus.RETRYING: frozenset({PublicationStatus.PUBLISHING, PublicationStatus.FAILED}),
    PublicationStatus.FAILED: frozenset({PublicationStatus.PUBLISHING}),
    PublicationStatus.CONFLICT: frozenset(),
    PublicationStatus.RECONCILIATION_REQUIRED: frozenset(),
    PublicationStatus.SUCCEEDED: frozenset(),
}


_OUTBOX_TRANSITIONS: dict[OutboxState, frozenset[OutboxState]] = {
    OutboxState.PENDING: frozenset({OutboxState.CLAIMED}),
    OutboxState.CLAIMED: frozenset({OutboxState.SENT, OutboxState.FAILED}),
    OutboxState.FAILED: frozenset({OutboxState.CLAIMED, OutboxState.DEAD_LETTER}),
    OutboxState.SENT: frozenset(),
    OutboxState.DEAD_LETTER: frozenset(),
}


def can_transition(current: PublicationStatus, target: PublicationStatus) -> bool:
    return target in _TRANSITIONS.get(current, frozenset())


def apply_transition(current: PublicationStatus, target: PublicationStatus) -> PublicationStatus:
    if not can_transition(current, target):
        raise ValueError(f"illegal publication transition {current} -> {target}")
    return target


def apply_outbox_transition(current: OutboxState, target: OutboxState) -> OutboxState:
    allowed = _OUTBOX_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ValueError(f"illegal outbox transition {current} -> {target}")
    return target


def assert_not_succeeded_to_publishing(
    current: PublicationStatus, target: PublicationStatus
) -> None:
    if current is PublicationStatus.SUCCEEDED and target is PublicationStatus.PUBLISHING:
        raise ValueError("SUCCEEDED must not transition to PUBLISHING")
