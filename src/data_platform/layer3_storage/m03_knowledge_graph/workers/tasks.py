"""Bounded M03 page loop with post-commit M04 acknowledgment."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal, Protocol

from data_platform.layer3_storage.m03_knowledge_graph.application import MaterializeGraphPage
from data_platform.layer3_storage.m03_knowledge_graph.ports import MetadataAuthority
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphCheckpointAcknowledgmentV1,
    GraphMaterializationTaskV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import GraphWritePageV1

GRAPH_MATERIALIZATION_TASK = "layer3.m03.graph-materialization.v1"
GRAPH_MATERIALIZATION_QUEUE = "layer3.materialization.v1"
GRAPH_TASK_PAYLOAD = "data-platform.l3.m03.graph-materialization-task.v1"


class GraphPageSource(Protocol):
    def pages(self, task: GraphMaterializationTaskV1) -> Iterable[GraphWritePageV1]: ...


@dataclass(frozen=True, slots=True)
class GraphMaterializationOutcome:
    status: Literal["COMPLETED", "PARTIAL", "FAILED", "RETRY"]
    route_id: str
    pages_committed: int
    pages_unchanged: int
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "route_id": self.route_id,
            "pages_committed": self.pages_committed,
            "pages_unchanged": self.pages_unchanged,
            "error_code": self.error_code,
        }


class GraphArtifactMaterializer:
    def __init__(
        self,
        *,
        source: GraphPageSource,
        materialize: MaterializeGraphPage,
        metadata: MetadataAuthority,
        clock: Callable[[], float] = time.monotonic,
        deadline_seconds: float = 25.0,
        max_pages_per_run: int = 10_000,
    ) -> None:
        if not 0 < deadline_seconds <= 120 or max_pages_per_run < 1:
            raise ValueError("invalid graph materialization budget")
        self._source = source
        self._materialize = materialize
        self._metadata = metadata
        self._clock = clock
        self._deadline_seconds = deadline_seconds
        self._max_pages = max_pages_per_run

    def run(self, task: GraphMaterializationTaskV1) -> GraphMaterializationOutcome:
        self._metadata.validate_task(task)
        started = self._clock()
        committed = unchanged = 0
        for page in self._source.pages(task):
            if (
                committed + unchanged >= self._max_pages
                or self._clock() - started > self._deadline_seconds
            ):
                return GraphMaterializationOutcome("PARTIAL", task.route_id, committed, unchanged)
            result = self._materialize.execute(page)
            if result.status in {"CONFLICT", "REJECTED"} or result.receipt is None:
                error = result.error
                return GraphMaterializationOutcome(
                    "RETRY" if error is not None and error.retryable else "FAILED",
                    task.route_id,
                    committed,
                    unchanged,
                    error.code if error else "GRAPH_WRITE_FAILED",
                )
            receipt = result.receipt
            self._metadata.acknowledge(
                GraphCheckpointAcknowledgmentV1(
                    organization_id=receipt.organization_id,
                    route_id=receipt.route_id,
                    page_key=receipt.page_key,
                    graph_root=receipt.graph_root,
                    page_checksum=receipt.page_checksum,
                )
            )
            if result.status == "INSERTED":
                committed += 1
            else:
                unchanged += 1
        return GraphMaterializationOutcome("COMPLETED", task.route_id, committed, unchanged)


__all__ = [
    "GRAPH_MATERIALIZATION_QUEUE",
    "GRAPH_MATERIALIZATION_TASK",
    "GRAPH_TASK_PAYLOAD",
    "GraphArtifactMaterializer",
    "GraphMaterializationOutcome",
    "GraphPageSource",
]
