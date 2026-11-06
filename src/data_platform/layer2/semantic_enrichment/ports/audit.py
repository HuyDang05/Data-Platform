"""Sanitized audit and bounded metrics."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AuditRecord:
    organization_id: str
    action: str
    object_ref: str
    checksum: str
    result_code: str
    labels: tuple[tuple[str, str], ...] = ()


class AuditPort(Protocol):
    def record(self, event: AuditRecord) -> None: ...
    def observe(self, metric: str, value: int, labels: tuple[tuple[str, str], ...]) -> None: ...


__all__ = ["AuditPort", "AuditRecord"]
