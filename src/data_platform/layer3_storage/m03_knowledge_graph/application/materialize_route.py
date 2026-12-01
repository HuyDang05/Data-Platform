"""Materialize one exact M04 ENTITY_RESOLUTION route into Neo4j pages and report to M04.

A run resumes after the last page M04 acknowledged; each committed page's graph root is folded
into the route progress chain, whose final value is the route result root.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Literal, Protocol

from data_platform.layer3_storage.m03_knowledge_graph.application.materialize_page import (
    MaterializeGraphPage,
)
from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import GraphDomainError
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import GraphWritePageV1
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
    RouteResultV1,
    chain_route_root,
)

RunStatus = Literal["COMPLETED", "PARTIAL", "FAILED_RETRYABLE", "FAILED_INTEGRITY"]


class GraphSourceError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class GraphPageDraft:
    page_number: int
    page: GraphWritePageV1


class GraphRoutePageSource(Protocol):
    skipped_relations: int

    def pages(self, route: MaterializationRouteV1) -> Iterator[GraphPageDraft]: ...


class GraphRouteAuthority(Protocol):
    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1: ...

    def validate(self, route: MaterializationRouteV1, reference_ids: tuple[str, ...]) -> bool: ...

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class GraphRouteRun:
    status: RunStatus
    route_id: str
    pages: int
    item_count: int
    skipped_relations: int
    result: RouteResultV1 | None = None
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "route_id": self.route_id,
            "pages": self.pages,
            "item_count": self.item_count,
            "skipped_relations": self.skipped_relations,
            "error_code": self.error_code,
        }


class MaterializeGraphRoute:
    def __init__(
        self,
        source: GraphRoutePageSource,
        materialize: MaterializeGraphPage,
        authority: GraphRouteAuthority,
        *,
        deadline_seconds: float = 20.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0 < deadline_seconds <= 120:
            raise ValueError("invalid graph route deadline")
        self._source = source
        self._materialize = materialize
        self._authority = authority
        self._deadline = deadline_seconds
        self._monotonic = monotonic

    def execute(self, route: MaterializationRouteV1) -> GraphRouteRun:
        if route.target_module != "L3-M03" or route.group_kind != "ENTITY_RESOLUTION":
            return self._failed(route, "FAILED_INTEGRITY", "L3-M03-ROUTE-NOT-GRAPH", 0, 0)
        # Reading the source and skipping committed pages never consumes the write budget,
        # and every run commits at least one new page, so a route always progresses.
        started: float | None = None
        pages = items = 0
        try:
            if not self._authority.validate(route, (route.artifact_id,)):
                return self._failed(route, "FAILED_INTEGRITY", "L3-M03-REFERENCE-GAP", 0, 0)
            progress = self._authority.checkpoint(route)
            chain, items = progress.chain_root, progress.item_count
            for draft in self._source.pages(route):
                if draft.page_number <= progress.last_page:
                    continue  # committed and acknowledged by an earlier run of this route
                now = self._monotonic()
                if started is None:
                    started = now  # the write budget starts at the first new page of this run
                elif now - started > self._deadline:
                    return GraphRouteRun("PARTIAL", route.route_id, pages, items, self._skipped())
                result = self._materialize.execute(draft.page)
                if result.receipt is None:
                    error = result.error
                    code = error.code if error else "L3-M03-GRAPH-WRITE-FAILED"
                    status: RunStatus = (
                        "FAILED_RETRYABLE"
                        if error is not None and error.retryable
                        else "FAILED_INTEGRITY"
                    )
                    return self._failed(route, status, code, pages, items)
                receipt = result.receipt
                chain = chain_route_root(chain, receipt.graph_root)
                self._authority.acknowledge(
                    route,
                    page_number=draft.page_number,
                    item_root=chain,
                    item_count=receipt.accepted_count,
                )
                pages += 1
                items += receipt.accepted_count
        except GraphSourceError as error:
            return self._failed(route, "FAILED_INTEGRITY", error.code, pages, items)
        except GraphDomainError as error:
            code = f"L3-M03-{getattr(error.code, 'value', error.code)}"
            return self._failed(route, "FAILED_INTEGRITY", code, pages, items)
        except (ValueError, LookupError):
            return self._failed(route, "FAILED_INTEGRITY", "L3-M03-SOURCE-INVALID", pages, items)
        except Exception:
            return self._failed(route, "FAILED_RETRYABLE", "L3-M03-GRAPH-UNAVAILABLE", pages, items)
        result_v1 = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M03",
            attempt=route.attempt,
            state="VERIFIED",
            item_count=items,
            item_root=chain,
        )
        return GraphRouteRun("COMPLETED", route.route_id, pages, items, self._skipped(), result_v1)

    def _skipped(self) -> int:
        return int(getattr(self._source, "skipped_relations", 0))

    def _failed(
        self, route: MaterializationRouteV1, status: RunStatus, code: str, pages: int, items: int
    ) -> GraphRouteRun:
        result = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M03",
            attempt=route.attempt,
            state="FAILED_INTEGRITY" if status == "FAILED_INTEGRITY" else "FAILED_RETRYABLE",
            safe_error_code=code[:128],
        )
        return GraphRouteRun(status, route.route_id, pages, items, self._skipped(), result, code)


__all__ = [
    "GraphPageDraft",
    "GraphRouteAuthority",
    "GraphRoutePageSource",
    "GraphRouteRun",
    "GraphSourceError",
    "MaterializeGraphRoute",
]
