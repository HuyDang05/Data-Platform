"""Atomic external quota reservation boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..domain.requests import VerifiedPrincipal


@dataclass(frozen=True, slots=True)
class QuotaReservation:
    reservation_id: str
    accepted: bool
    retry_after_seconds: int | None = None


class QuotaPort(Protocol):
    async def reserve(self, principal: VerifiedPrincipal) -> QuotaReservation: ...


__all__ = ["QuotaPort", "QuotaReservation"]
