"""Safe audit append-and-acknowledge boundary."""

from __future__ import annotations

from typing import Protocol

from ..public.v1 import KnowledgeAccessAuditMetadataV1


class AuditPort(Protocol):
    async def append_and_acknowledge(self, event: KnowledgeAccessAuditMetadataV1) -> None: ...


__all__ = ["AuditPort"]
