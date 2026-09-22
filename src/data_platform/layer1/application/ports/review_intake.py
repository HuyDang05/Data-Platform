"""Create review tasks from completed classification runs."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID


class ReviewIntake(Protocol):
    def ingest_classification(self, tenant_id: str, run_id: UUID) -> UUID | None: ...
