"""Security recording for Layer 2 intake integrity failures."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID


class IntakeSecurityRecorder(Protocol):
    def record_idempotency_conflict(
        self,
        *,
        tenant_id: str,
        correlation_id: UUID,
        event_id: UUID,
        run_id: UUID | None,
    ) -> None: ...
