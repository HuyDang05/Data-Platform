"""Logical Layer 2 outbox identity and dispatch transitions."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

ENQUEUE_STRUCTURED_EXTRACTION = "enqueue_structured_extraction"
LAYER2_OUTBOX_MAX_ATTEMPTS = 3


class Layer2OutboxState(StrEnum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    SENT = "SENT"
    FAILED = "FAILED"
    DEAD_LETTER = "DEAD_LETTER"


_TRANSITIONS: dict[Layer2OutboxState, frozenset[Layer2OutboxState]] = {
    Layer2OutboxState.PENDING: frozenset({Layer2OutboxState.CLAIMED}),
    Layer2OutboxState.CLAIMED: frozenset(
        {Layer2OutboxState.SENT, Layer2OutboxState.FAILED, Layer2OutboxState.DEAD_LETTER}
    ),
    Layer2OutboxState.FAILED: frozenset({Layer2OutboxState.CLAIMED, Layer2OutboxState.DEAD_LETTER}),
    Layer2OutboxState.SENT: frozenset(),
    Layer2OutboxState.DEAD_LETTER: frozenset(),
}


def logical_outbox_key(tenant_id: str, run_id: UUID, command_type: str) -> tuple[str, UUID, str]:
    return (tenant_id, run_id, command_type)


def apply_layer2_outbox_transition(current: str, target: str) -> Layer2OutboxState:
    source = Layer2OutboxState(current)
    destination = Layer2OutboxState(target)
    if destination not in _TRANSITIONS.get(source, frozenset()):
        raise ValueError(f"illegal Layer 2 outbox transition {source} -> {destination}")
    return destination


def retry_available_at(now: datetime, attempt_count: int) -> datetime:
    delay = min(2 ** max(attempt_count - 1, 0), 8)
    return now + timedelta(seconds=delay)


def enqueue_structured_extraction_command(
    *,
    tenant_id: str,
    run_id: UUID,
    route: str,
    correlation_id: UUID,
    created_at: datetime,
    command_id: UUID | None = None,
) -> dict[str, object]:
    return {
        "command_id": command_id or uuid4(),
        "tenant_id": tenant_id,
        "run_id": run_id,
        "command_type": ENQUEUE_STRUCTURED_EXTRACTION,
        "payload": {
            "run_id": str(run_id),
            "tenant_id": tenant_id,
            "route": route,
            "correlation_id": str(correlation_id),
        },
        "state": Layer2OutboxState.PENDING.value,
        "attempt_count": 0,
        "last_error_code": None,
        "available_at": None,
        "correlation_id": correlation_id,
        "created_at": created_at,
        "updated_at": created_at,
    }
