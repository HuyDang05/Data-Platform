"""Injected ports for one bounded graph retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from ..domain.bindings import SnapshotBinding
from ..domain.topology import GraphNode, GraphPath, StoredEdge
from ..domain.values import Authorization, Directive


@dataclass(frozen=True, slots=True)
class GraphReadRequest:
    organization_id: str
    correlation_id: str
    authorization: Authorization
    binding: SnapshotBinding
    directive: Directive
    max_depth: int
    limit: int
    cursor: str | None
    timeout_ms: int


GraphReadStatus = Literal["READY", "NOT_READY", "DENIED", "UNAVAILABLE"]


@dataclass(frozen=True, slots=True)
class GraphReadOutcome:
    status: GraphReadStatus
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[StoredEdge, ...] = ()
    paths: tuple[GraphPath, ...] = ()
    next_cursor: str | None = None
    error_code: str | None = None
    retryable: bool = False


class GraphReadProtocol(Protocol):
    def read(self, request: GraphReadRequest) -> GraphReadOutcome: ...


class Clock(Protocol):
    def monotonic_ms(self) -> int: ...


class Cancellation(Protocol):
    def cancelled(self) -> bool: ...


class TelemetrySink(Protocol):
    def record(self, event: str, fields: dict[str, int | str | bool]) -> None: ...


__all__ = [
    "Cancellation",
    "Clock",
    "GraphReadOutcome",
    "GraphReadProtocol",
    "GraphReadRequest",
    "GraphReadStatus",
    "TelemetrySink",
]
