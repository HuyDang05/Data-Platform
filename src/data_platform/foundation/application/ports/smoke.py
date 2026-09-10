"""Application-owned persistence and publishing ports for diagnostic smoke runs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID


class SmokeRepository(Protocol):
    """Durable source of truth for a logical smoke run."""

    def add(self, values: Mapping[str, object]) -> UUID:
        """Insert one validated run intent and return its logical identifier."""
        ...

    def get_scoped(
        self, *, run_id: UUID, environment_id: str, tenant_id: str, actor_id: str
    ) -> Mapping[str, object] | None:
        """Read a run only through its complete authorization scope."""
        ...


class SmokePublisher(Protocol):
    """Publish a reference-only message for an already durable run."""

    def publish(self, message: Mapping[str, object], *, task_id: UUID) -> None:
        """Publish within the configured finite operation budget."""
        ...
