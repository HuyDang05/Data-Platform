"""Organization-scoped M08 identifiers."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScopedId:
    organization_id: str
    value: str

    def __post_init__(self) -> None:
        if not self.organization_id or not self.value:
            raise ValueError("scoped identifier values are required")


__all__ = ["ScopedId"]
