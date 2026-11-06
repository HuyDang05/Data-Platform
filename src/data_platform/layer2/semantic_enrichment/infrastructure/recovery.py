"""Bounded stale-session and uncertain-effect recovery helpers."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class Recoverable(Protocol):
    session_id: str
    lease_expires_at: datetime


@dataclass(frozen=True, slots=True)
class RecoveryClaim:
    session_id: str
    checkpoint_kind: str


def claim_expired(
    items: tuple[Recoverable, ...], now: datetime, *, limit: int = 100
) -> tuple[RecoveryClaim, ...]:
    if limit < 1 or limit > 500:
        raise ValueError("recovery scan limit is out of bounds")
    return tuple(
        RecoveryClaim(item.session_id, "UNCERTAIN_EFFECT_RECONCILIATION")
        for item in sorted(items, key=lambda value: value.session_id)
        if item.lease_expires_at <= now
    )[:limit]
