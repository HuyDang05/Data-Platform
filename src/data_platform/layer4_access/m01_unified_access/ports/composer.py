"""L4-M07 evidence composition boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..domain.snapshots import SnapshotSet
from .planner import RetrievalPlan
from .retrievers import RetrievalOutcome


@dataclass(frozen=True, slots=True)
class Composition:
    status: str
    payload: dict[str, Any]
    result_count: int
    evidence_complete: bool
    warnings: tuple[str, ...] = ()
    #: Results are supported only by lineage with optional gaps (honest PARTIAL).
    evidence_partial: bool = False


class ComposerPort(Protocol):
    async def compose(
        self,
        plan: RetrievalPlan,
        outcomes: tuple[RetrievalOutcome, ...],
        snapshots: SnapshotSet,
        maximum_response_bytes: int,
    ) -> Composition: ...


__all__ = ["ComposerPort", "Composition"]
