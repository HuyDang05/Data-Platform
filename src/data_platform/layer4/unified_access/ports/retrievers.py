"""Typed opaque retrieval branch boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..domain.outcomes import BranchState
from ..domain.snapshots import SnapshotSet
from .planner import PlanBranch
from .policy import AuthorizedContext


@dataclass(frozen=True, slots=True)
class RetrievalOutcome:
    branch_id: str
    state: BranchState
    items: tuple[dict[str, Any], ...] = ()
    warning_code: str | None = None


class RetrieverPort(Protocol):
    async def execute(
        self,
        branch: PlanBranch,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
        deadline_monotonic: float,
    ) -> RetrievalOutcome: ...


class RetrieverRegistry(Protocol):
    def for_modality(self, modality: str) -> RetrieverPort | None: ...


__all__ = ["RetrievalOutcome", "RetrieverPort", "RetrieverRegistry"]
