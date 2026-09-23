"""Persistence port for Publication aggregates."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.publication import Publication, PublicationAttempt


class PublicationStore(Protocol):
    def insert_pending(self, publication: Publication) -> None: ...

    def get(self, tenant_id: str, publication_id: UUID) -> Publication | None: ...

    def find_by_idempotency(self, tenant_id: str, idempotency_key: str) -> Publication | None: ...

    def append_attempt(
        self, tenant_id: str, publication_id: UUID, attempt: PublicationAttempt
    ) -> None: ...
