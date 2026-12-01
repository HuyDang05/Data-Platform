"""Immutable shared values for L4-M06."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType


def require_text(value: str, name: str) -> None:
    if not value or value.strip() != value or any(ord(char) < 32 for char in value):
        raise ValueError(f"{name} is invalid")


def require_checksum(value: str, name: str) -> None:
    if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


class Availability(StrEnum):
    PRESENT = "PRESENT"
    NOT_PROVIDED = "NOT_PROVIDED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: int
    checksum: str

    def __post_init__(self) -> None:
        require_text(self.id, "version id")
        if self.version < 1:
            raise ValueError("version must be positive")
        require_checksum(self.checksum, "version checksum")


@dataclass(frozen=True, slots=True)
class AvailabilityValue:
    availability: Availability | str
    value: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "availability", Availability(self.availability))
        if (self.availability is Availability.PRESENT) != (self.value is not None):
            raise ValueError("only PRESENT availability has a value")


@dataclass(frozen=True, slots=True)
class AuthorizedContext:
    principal_id: str
    organization_id: str
    purpose_code: str
    policy: VersionRef
    permitted_scope_keys: tuple[str, ...]
    filters: Mapping[str, tuple[str, ...] | str | None] = field(default_factory=dict)
    obligation_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in ("principal_id", "organization_id", "purpose_code"):
            require_text(getattr(self, name), name)
        scopes = tuple(sorted(set(self.permitted_scope_keys)))
        if not scopes or len(scopes) > 4:
            raise ValueError("authorized scopes must contain one to four values")
        object.__setattr__(self, "permitted_scope_keys", scopes)
        object.__setattr__(self, "obligation_codes", tuple(sorted(set(self.obligation_codes))))
        object.__setattr__(self, "filters", MappingProxyType(dict(self.filters)))


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    remaining_deadline_ms: int
    port_timeout_ms: int
    max_attempts: int = 1
    max_calls: int = 1
    max_pages: int = 1
    max_depth: int = 12
    max_edges: int = 12
    limit: int = 100

    def __post_init__(self) -> None:
        if self.remaining_deadline_ms < 1 or not 10 <= self.port_timeout_ms <= 5000:
            raise ValueError("deadline or port timeout is invalid")
        if not 1 <= self.max_attempts <= 3 or not 1 <= self.max_calls <= 3:
            raise ValueError("attempt/call budget is invalid")
        if (
            self.max_pages != 1
            or not 1 <= self.max_depth <= 12
            or not 1 <= self.max_edges <= 12
            or not 1 <= self.limit <= 100
        ):
            raise ValueError("execution bounds exceed the initial profile")


__all__ = [
    "AuthorizedContext",
    "Availability",
    "AvailabilityValue",
    "ExecutionBudget",
    "VersionRef",
    "require_checksum",
    "require_text",
]
