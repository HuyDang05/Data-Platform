"""External quota service adaptation without M01 persistence."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from ..domain.errors import DependencyUnavailable
from ..domain.requests import VerifiedPrincipal
from ..ports.quota import QuotaReservation


class ExternalQuotaAdapter:
    def __init__(
        self,
        reserve: Callable[[str, str], Awaitable[QuotaReservation]],
    ) -> None:
        self._reserve = reserve

    async def reserve(self, principal: VerifiedPrincipal) -> QuotaReservation:
        return await self._reserve(principal.principal_id, principal.organization_id)


class UnavailableQuotaAdapter:
    async def reserve(self, principal: VerifiedPrincipal) -> QuotaReservation:
        raise DependencyUnavailable("quota service is unavailable")


__all__ = ["ExternalQuotaAdapter", "UnavailableQuotaAdapter"]
