"""Typed UUID identifiers used at platform boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4


@dataclass(frozen=True, slots=True)
class UUIDIdentifier:
    """Immutable UUID value with canonical parsing and rendering."""

    value: UUID

    @classmethod
    def new(cls) -> UUIDIdentifier:
        return cls(uuid4())

    @classmethod
    def parse(cls, value: str | UUID) -> UUIDIdentifier:
        try:
            parsed = value if isinstance(value, UUID) else UUID(value)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(f"{cls.__name__} must be a valid UUID") from exc
        return cls(parsed)

    def __str__(self) -> str:
        return str(self.value)


class CorrelationId(UUIDIdentifier):
    """Identifier propagated through API, worker, logs, and audit."""


class RunId(UUIDIdentifier):
    """Logical identifier for a durable background run."""
