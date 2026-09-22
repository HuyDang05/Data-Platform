"""Transactional review outbox port. Payloads stay reference-only."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID


class ReviewOutbox(Protocol):
    def append(
        self,
        *,
        event_type: str,
        tenant_id: str,
        review_task_id: UUID,
        task_version: int,
        payload: Mapping[str, object],
        correlation_id: UUID,
    ) -> None: ...
