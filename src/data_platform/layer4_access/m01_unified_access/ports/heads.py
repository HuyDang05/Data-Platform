"""Authoritative per-scope head boundary."""

from __future__ import annotations

from typing import Protocol

from ..domain.snapshots import SnapshotSet
from .policy import AuthorizedContext


class HeadPort(Protocol):
    async def resolve(self, context: AuthorizedContext) -> SnapshotSet: ...

    async def revalidate(self, snapshots: SnapshotSet) -> None: ...


__all__ = ["HeadPort"]
