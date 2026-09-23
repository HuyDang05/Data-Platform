"""Transactional publication outbox port. Payloads stay reference-only."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol
from uuid import UUID


class PublicationOutbox(Protocol):
    def append(
        self,
        *,
        event_type: str,
        tenant_id: str,
        publication_id: UUID,
        payload: Mapping[str, object],
        correlation_id: UUID,
        occurred_at: datetime,
    ) -> None: ...
