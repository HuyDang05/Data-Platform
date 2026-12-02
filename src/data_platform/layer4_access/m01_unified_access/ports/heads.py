"""Authoritative per-scope head boundary."""

from __future__ import annotations

from typing import Protocol

from ..domain.snapshots import SnapshotSet
from .policy import AuthorizedContext

#: Snapshot selector modes a head port serves when it does not declare ``selector_modes``.
DEFAULT_SELECTOR_MODES = frozenset({"CURRENT"})


class HeadPort(Protocol):
    """Resolves the serving snapshot of every authorized scope.

    A port may declare ``selector_modes`` (for example ``{"CURRENT", "PINNED"}``); requests
    using any other selector are refused before resolution instead of silently served CURRENT.
    """

    async def resolve(self, context: AuthorizedContext) -> SnapshotSet: ...

    async def revalidate(self, snapshots: SnapshotSet) -> None: ...


__all__ = ["DEFAULT_SELECTOR_MODES", "HeadPort"]
