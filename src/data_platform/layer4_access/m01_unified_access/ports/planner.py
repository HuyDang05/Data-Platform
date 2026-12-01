"""L4-M02 bounded planning boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..domain.outcomes import Requirement
from ..domain.snapshots import SnapshotSet
from ..public.v1 import KnowledgeQueryV1
from .policy import AuthorizedContext


@dataclass(frozen=True, slots=True)
class PlanBranch:
    branch_id: str
    modality: str
    requirement: Requirement
    budget_ms: int
    depends_on: tuple[str, ...] = ()
    opaque: object | None = None


@dataclass(frozen=True, slots=True)
class RetrievalPlan:
    plan_id: str
    branches: tuple[PlanBranch, ...]
    #: The question names several entities: nothing is retrieved until the caller narrows it.
    needs_disambiguation: bool = False


class PlannerPort(Protocol):
    async def plan(
        self,
        query: KnowledgeQueryV1,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
    ) -> RetrievalPlan: ...


__all__ = ["PlanBranch", "PlannerPort", "RetrievalPlan"]
