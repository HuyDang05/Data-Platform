"""Persistence for structured-processing state beyond F008 intake writes."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID


class StructuredStore(Protocol):
    def get_workflow_snapshot(
        self, tenant_id: str, run_id: UUID
    ) -> dict[str, object] | None: ...

    def get_step_run(
        self, tenant_id: str, run_id: UUID, step_key: str
    ) -> dict[str, object] | None: ...

    def claim_pending_outbox(
        self,
        *,
        tenant_id: str,
        command_type: str,
        now: datetime,
    ) -> dict[str, object] | None: ...

    def optimistic_version(self, tenant_id: str, run_id: UUID) -> int | None: ...
