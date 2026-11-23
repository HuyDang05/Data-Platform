"""Application ports owned by L4-M08."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from ..public.v1 import PolicySnapshotV1, SafeAuditProjectionV1


class PolicySnapshotReader(Protocol):
    async def read_active(self, organization_id: str) -> PolicySnapshotV1 | None: ...
    async def observe(self, policy_id: str) -> tuple[int, str, str]: ...


class SnapshotAuthorityReader(Protocol):
    async def observe_pins(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, str]: ...


class AuditWriter(Protocol):
    async def write(self, projection: SafeAuditProjectionV1) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
