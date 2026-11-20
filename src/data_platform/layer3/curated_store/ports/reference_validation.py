"""L3-M04-owned reference validation receipt consumer protocol."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ReferenceValidationResult:
    valid: bool
    resolved_reference_ids: tuple[str, ...]
    safe_code: str | None = None


class ReferenceValidationPort(Protocol):
    def validate(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidationResult: ...


__all__ = ["ReferenceValidationPort", "ReferenceValidationResult"]
