"""Safe audit evidence port."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AuditFact:
    organization_id: str
    action: str
    actor_module: str
    correlation_id: str
    causation_id: str | None
    input_checksum: str
    output_checksum: str | None
    occurred_at: datetime


class AuditSink(Protocol):
    def record(self, fact: AuditFact) -> None: ...


__all__ = ["AuditFact", "AuditSink"]
