"""Closed and bounded graph query descriptions."""

from dataclasses import dataclass
from enum import StrEnum


class QueryFamily(StrEnum):
    NEIGHBORS = "NEIGHBORS"
    PATH = "PATH"


class Direction(StrEnum):
    OUTGOING = "OUTGOING"
    INCOMING = "INCOMING"
    BOTH = "BOTH"


@dataclass(frozen=True, slots=True)
class QueryBounds:
    family: QueryFamily
    depth: int = 1
    limit: int = 50
    timeout_ms: int = 1000

    def __post_init__(self) -> None:
        if not 1 <= self.depth <= 3:
            raise ValueError("graph query depth must be 1-3")
        if not 1 <= self.limit <= 100:
            raise ValueError("graph query limit must be 1-100")
        if not 10 <= self.timeout_ms <= 5000:
            raise ValueError("graph query timeout must be 10-5000ms")


def ordering_key(path: tuple[str, ...]) -> tuple[int, tuple[str, ...]]:
    return len(path), path


__all__ = ["Direction", "QueryBounds", "QueryFamily", "ordering_key"]
