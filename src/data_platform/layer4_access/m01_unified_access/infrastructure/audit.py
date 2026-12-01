"""Audit sink adapter with explicit acknowledgement semantics."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from ..domain.errors import AuditUnavailable
from ..public.v1 import KnowledgeAccessAuditMetadataV1


class AcknowledgedAuditAdapter:
    def __init__(self, append: Callable[[KnowledgeAccessAuditMetadataV1], Awaitable[bool]]) -> None:
        self._append = append

    async def append_and_acknowledge(self, event: KnowledgeAccessAuditMetadataV1) -> None:
        if not await self._append(event):
            raise AuditUnavailable("audit sink did not acknowledge")


class UnavailableAuditAdapter:
    async def append_and_acknowledge(self, event: KnowledgeAccessAuditMetadataV1) -> None:
        raise AuditUnavailable("audit sink is unavailable")


__all__ = ["AcknowledgedAuditAdapter", "UnavailableAuditAdapter"]
