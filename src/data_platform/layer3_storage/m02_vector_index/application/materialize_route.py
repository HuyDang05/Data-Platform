"""Materialize one exact M04 CHUNK_SETS/EMBEDDING_SETS route into M02 and report to M04.

Per page: register the page's evidence/source references with M04 → local atomic page commit →
M04 checkpoint acknowledgment (route progress chain). A run resumes from the last acknowledged
page and re-offers it: its exact replay is UNCHANGED and reports the artifact state, so a crash
after the final commit still ends ``VERIFIED``. Nothing becomes current here; visibility needs a
separate M04 COMPLETED receipt command.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from data_platform.layer3_storage.m02_vector_index.domain.errors import VectorIndexError
from data_platform.layer3_storage.m02_vector_index.ports import (
    MaterializationRoute,
    VectorPageSource,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    ReferenceValidationReceiptV1,
    VectorWritePortV1,
    VectorWriteRequestV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
    RouteResultV1,
    chain_route_root,
)

RunStatus = Literal["COMPLETED", "PARTIAL", "FAILED_RETRYABLE", "FAILED_INTEGRITY"]
_VECTOR_GROUPS = {"CHUNK_SETS", "EMBEDDING_SETS"}


class VectorRouteAuthority(Protocol):
    """The M04 surface M02 needs while it materializes one route."""

    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1: ...

    def register_references(
        self, route: MaterializationRouteV1, references: dict[str, tuple[str, ...]]
    ) -> None: ...

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class VectorRouteRun:
    status: RunStatus
    route_id: str
    pages: int
    item_count: int
    artifact_state: str
    result: RouteResultV1 | None = None
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "route_id": self.route_id,
            "pages": self.pages,
            "item_count": self.item_count,
            "artifact_state": self.artifact_state,
            "error_code": self.error_code,
        }


def vector_route(route: MaterializationRouteV1) -> MaterializationRoute:
    """Translate the M04 dispatch contract into the M02 route port (rejects foreign routes)."""
    receipt = route.reference_validation_receipt
    return MaterializationRoute(
        organization_id=route.organization_id,
        correlation_id=route.correlation_id,
        manifest_id=route.manifest_id,
        manifest_version=route.manifest_version,
        manifest_checksum=route.manifest_checksum,
        scope_key=route.scope_key,
        group_kind=route.group_kind,
        artifact_id=route.artifact_id,
        artifact_version=route.artifact_version,
        artifact_checksum=route.artifact_checksum,
        producer_module=route.producer_module,
        reference_validation_receipt=ReferenceValidationReceiptV1(
            receipt_id=receipt.receipt_id,
            receipt_checksum=receipt.receipt_checksum,
            reference_set_root=receipt.reference_set_root,
        ),
        route_id=route.route_id,
    )


def page_references(request: VectorWriteRequestV1) -> dict[str, tuple[str, ...]]:
    """Every evidence/source reference the M02 writer validates for this page."""
    evidence: set[str] = set()
    sources: set[str] = set()
    for item in request.items:
        evidence.update(getattr(item, "evidence_reference_ids", ()))
        sources.update(getattr(item, "source_reference_ids", ()))
    return {"EVIDENCE": tuple(sorted(evidence)), "SOURCE": tuple(sorted(sources))}


class MaterializeVectorRoute:
    def __init__(
        self,
        pages: VectorPageSource,
        writer: VectorWritePortV1,
        authority: VectorRouteAuthority,
        *,
        deadline_seconds: float = 20.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0 < deadline_seconds <= 120:
            raise ValueError("invalid vector route deadline")
        self._pages = pages
        self._writer = writer
        self._authority = authority
        self._deadline = deadline_seconds
        self._monotonic = monotonic

    def execute(self, route: MaterializationRouteV1) -> VectorRouteRun:
        if (
            route.target_module != "L3-M02"
            or route.group_kind not in _VECTOR_GROUPS
            or route.producer_module != "L2-M07"
        ):
            return self._failed(route, "FAILED_INTEGRITY", "L3-M02-ROUTE-NOT-VECTOR", 0, 0, "NONE")
        # Reading the source and skipping committed pages never consumes the write budget,
        # and every run commits at least one new page, so a route always progresses.
        started: float | None = None
        pages = items = 0
        state = "MATERIALIZING"
        try:
            target = vector_route(route)
            progress = self._authority.checkpoint(route)
            chain, items = progress.chain_root, progress.item_count
            for request in self._pages.pages(target, start_page=max(1, progress.last_page)):
                now = self._monotonic()
                if started is None:
                    started = now  # the write budget starts at the first new page of this run
                elif now - started > self._deadline:
                    return VectorRouteRun("PARTIAL", route.route_id, pages, items, state)
                replay = request.page_number <= progress.last_page
                if not replay:
                    self._authority.register_references(route, page_references(request))
                result = self._writer.write(request)
                state = result.artifact_state
                if result.status == "FAILED":
                    error = result.error
                    code = error.code if error else "L3-M02-RETRYABLE-STORE"
                    status: RunStatus = (
                        "FAILED_RETRYABLE"
                        if error is not None and error.retryable
                        else "FAILED_INTEGRITY"
                    )
                    return self._failed(route, status, code, pages, items, state)
                if replay:
                    continue  # already folded into the acknowledged chain
                chain = chain_route_root(chain, result.item_root)
                self._authority.acknowledge(
                    route,
                    page_number=request.page_number,
                    item_root=chain,
                    item_count=len(request.items),
                )
                pages += 1
                items += len(request.items)
        except VectorIndexError as error:
            status = "FAILED_RETRYABLE" if error.retryable else "FAILED_INTEGRITY"
            return self._failed(route, status, error.code, pages, items, state)
        except (ValueError, LookupError):
            return self._failed(
                route, "FAILED_INTEGRITY", "L3-M02-SOURCE-INVALID", pages, items, state
            )
        except Exception:
            return self._failed(
                route, "FAILED_RETRYABLE", "L3-M02-RETRYABLE-STORE", pages, items, state
            )
        if state != "VERIFIED":
            return self._failed(
                route, "FAILED_INTEGRITY", "L3-M02-INCOMPLETE-SET", pages, items, state
            )
        result_v1 = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M02",
            attempt=route.attempt,
            state="VERIFIED",
            item_count=items,
            item_root=chain,
        )
        return VectorRouteRun("COMPLETED", route.route_id, pages, items, state, result_v1)

    @staticmethod
    def _failed(
        route: MaterializationRouteV1,
        status: RunStatus,
        code: str,
        pages: int,
        items: int,
        state: str,
    ) -> VectorRouteRun:
        result = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M02",
            attempt=route.attempt,
            state="FAILED_INTEGRITY" if status == "FAILED_INTEGRITY" else "FAILED_RETRYABLE",
            safe_error_code=code[:128],
        )
        return VectorRouteRun(status, route.route_id, pages, items, state, result, code)


__all__ = [
    "MaterializeVectorRoute",
    "VectorRouteAuthority",
    "VectorRouteRun",
    "page_references",
    "vector_route",
]
