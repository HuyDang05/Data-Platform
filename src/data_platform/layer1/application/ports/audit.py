"""Audit boundary for Layer 1 commands and worker operations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.shared.contracts.access import AccessContext


@dataclass(frozen=True, slots=True)
class Layer1AuditFact:
    action: str
    target_type: str
    target_id: UUID | None
    result: str
    error_code: str | None
    occurred_at: datetime


class Layer1Audit(Protocol):
    def record(self, context: AccessContext, fact: Layer1AuditFact) -> None: ...
