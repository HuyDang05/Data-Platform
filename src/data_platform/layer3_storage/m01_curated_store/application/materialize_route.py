"""Materialize one exact M04 route into M01 pages and report the outcome to M04.

Every page is idempotent (identity + checksum + canonical root). A run resumes after the last page
M04 acknowledged and folds each newly committed page root into the route progress chain, which is
the acknowledged checkpoint root; the final chain value is the route result root. A crash between
the store commit and the acknowledgment replays that page as UNCHANGED.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from data_platform.layer3_storage.m01_curated_store.domain.integrity import canonical_root
from data_platform.layer3_storage.m01_curated_store.ports.route_sources import (
    CuratedPageDraft,
    CuratedPageSource,
    CuratedSourceError,
    CuratedSourceUnavailable,
    RouteAuthority,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedWritePortV1,
    CuratedWriteRequestV1,
    ReferenceValidationReceiptV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
    RouteResultV1,
    chain_route_root,
)

LOGGER = logging.getLogger(__name__)
RunStatus = Literal["COMPLETED", "PARTIAL", "FAILED_RETRYABLE", "FAILED_INTEGRITY"]
_CURATED_GROUPS = {
    "NORMALIZED_RECORDS",
    "NORMALIZED_TEXT",
    "ENTITY_RESOLUTION",
    "SEMANTIC_ARTIFACTS",
}
#: Groups whose routes span many source pages and resume across runs.
_MULTI_PAGE_GROUPS = frozenset({"NORMALIZED_RECORDS", "NORMALIZED_TEXT", "ENTITY_RESOLUTION"})


@dataclass(frozen=True, slots=True)
class CuratedRouteRun:
    status: RunStatus
    route_id: str
    pages: int
    item_count: int
    skipped_items: int
    result: RouteResultV1 | None = None
    error_code: str | None = None
    carried: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "carried": self.carried,
            "route_id": self.route_id,
            "pages": self.pages,
            "item_count": self.item_count,
            "skipped_items": self.skipped_items,
            "error_code": self.error_code,
        }


def page_references(items: tuple[object, ...]) -> dict[str, tuple[str, ...]]:
    """Every reference the M01 writer validates, grouped by kind for M04 registration."""
    evidence: set[str] = set()
    sources: set[str] = set()
    classifications: set[str] = set()
    for item in items:
        evidence.update(getattr(item, "evidence_reference_ids", ()))
        sources.update(getattr(item, "source_reference_ids", ()))
        classifications.add(item.classification.binding_ref)  # type: ignore[attr-defined]
        for value in getattr(item, "fields", {}).values():
            evidence.update(value.evidence_reference_ids)
            classifications.add(value.classification.binding_ref)
    return {
        "EVIDENCE": tuple(sorted(evidence)),
        "SOURCE": tuple(sorted(sources)),
        "CLASSIFICATION": tuple(sorted(classifications)),
    }


class MaterializeCuratedRoute:
    def __init__(
        self,
        source: CuratedPageSource,
        writer: CuratedWritePortV1,
        authority: RouteAuthority,
        *,
        deadline_seconds: float = 20.0,
        multi_page_deadline_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
        carry: Callable[[MaterializationRouteV1], tuple[tuple[int, str], ...] | None] | None = None,
    ) -> None:
        if not 0 < deadline_seconds <= 120 or not 0 < multi_page_deadline_seconds <= 120:
            raise ValueError("invalid curated route deadline")
        self._source = source
        self._writer = writer
        self._authority = authority
        self._deadline = deadline_seconds
        # A resumed multi-page run first re-reads its committed source pages to skip them, so
        # a longer write budget means fewer runs and fewer re-reads of the same Layer 2 pages.
        self._multi_page_deadline = multi_page_deadline_seconds
        self._monotonic = monotonic
        self._carry = carry

    def execute(self, route: MaterializationRouteV1) -> CuratedRouteRun:
        if route.target_module != "L3-M01" or route.group_kind not in _CURATED_GROUPS:
            return self._failed(route, "FAILED_INTEGRITY", "L3-M01-ROUTE-NOT-CURATED", 0, 0, 0)
        # Reading the source and skipping committed pages never consumes the write budget,
        # and every run commits at least one new page, so a route always progresses.
        started: float | None = None
        pages = items = skipped = 0
        progress: RouteCheckpointV1 | None = None
        chain = RouteCheckpointV1.start().chain_root
        try:
            carried = self._carry(route) if self._carry is not None else None
            if carried is not None:
                # Unchanged since an activated manifest: same pages, same roots, no re-read.
                for count, page_root in carried:
                    chain = chain_route_root(chain, page_root)
                    items += count
                return self._verified(route, len(carried), items, 0, chain, carried=True)
            # Multi-page groups read their checkpoint up front, so a resumed run never rewrites
            # page 1 and never starts its write budget before the skip. Semantic artifacts
            # (single-page) read it only once a second page exists: their chain restarts from
            # the seed deterministically. A written page is acknowledged only when another page
            # follows: the final page travels with the route result. A crash in between
            # replays the page as UNCHANGED.
            skip_through = 0
            pending: tuple[int, str, int] | None = None
            deadline = (
                self._multi_page_deadline
                if route.group_kind in _MULTI_PAGE_GROUPS
                else self._deadline
            )
            if route.group_kind in _MULTI_PAGE_GROUPS:
                progress = self._authority.checkpoint(route)
                skip_through = progress.last_page
                if skip_through:
                    chain, items = progress.chain_root, progress.item_count
            for draft in self._source.pages(route):
                if not draft.items:  # nothing to write (e.g. every item skipped with a count)
                    skipped += draft.skipped_items
                    continue
                if draft.page_number >= 2 and progress is None:
                    progress = self._authority.checkpoint(route)
                    if progress.last_page >= draft.page_number:  # resume an earlier run
                        skip_through = progress.last_page
                        chain, items, pending = progress.chain_root, progress.item_count, None
                        # The rewrite of page 1 was a replay: the write budget and page count
                        # restart at the first page this run really adds.
                        started, pages = None, 0
                if draft.page_number <= skip_through:
                    continue  # committed and acknowledged by an earlier run of this route
                now = self._monotonic()
                if started is None:
                    started = now  # the write budget starts at the first new page of this run
                elif now - started > deadline:
                    self._acknowledge(route, pending)
                    return CuratedRouteRun("PARTIAL", route.route_id, pages, items, skipped)
                self._acknowledge(route, pending)
                skipped += draft.skipped_items
                chain = self._write(route, draft, chain)
                pending = (draft.page_number, chain, len(draft.items))
                pages += 1
                items += len(draft.items)
        except CuratedSourceError as error:
            return self._failed(route, "FAILED_INTEGRITY", error.code, pages, items, skipped)
        except CuratedSourceUnavailable as error:
            return self._failed(route, "FAILED_RETRYABLE", error.code, pages, items, skipped)
        except (ValueError, LookupError):
            return self._failed(
                route, "FAILED_INTEGRITY", "L3-M01-SOURCE-INVALID", pages, items, skipped
            )
        except Exception as error:
            # Classes, SQLSTATE and the driver's first message line (pooler errors such as
            # checkout timeouts carry no SQLSTATE); never the statement or its parameters.
            origin = getattr(error, "orig", None)
            LOGGER.warning(
                "l3_m01_route_retryable error=%s origin=%s sqlstate=%s pages=%s detail=%s",
                type(error).__name__,
                type(origin).__name__ if origin is not None else None,
                getattr(origin, "sqlstate", None),
                pages,
                (str(origin).splitlines() or [""])[0][:160] if origin is not None else None,
            )
            return self._failed(
                route, "FAILED_RETRYABLE", "L3-M01-RETRYABLE-STORE", pages, items, skipped
            )
        return self._verified(route, pages, items, skipped, chain)

    @staticmethod
    def _verified(
        route: MaterializationRouteV1,
        pages: int,
        items: int,
        skipped: int,
        chain: str,
        *,
        carried: bool = False,
    ) -> CuratedRouteRun:
        result = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M01",
            attempt=route.attempt,
            state="VERIFIED",
            item_count=items,
            item_root=chain,
        )
        return CuratedRouteRun(
            "COMPLETED", route.route_id, pages, items, skipped, result, carried=carried
        )

    def _write(self, route: MaterializationRouteV1, draft: CuratedPageDraft, chain: str) -> str:
        request = self.request(route, draft)
        expected_root = canonical_root([item.model_dump(mode="json") for item in draft.items])
        self._authority.register_references(route, page_references(draft.items))
        result = self._writer.write(request)
        if result.status == "FAILED":
            code = result.error.code if result.error else "L3-M01-RETRYABLE-STORE"
            if result.error is not None and result.error.retryable:
                raise CuratedSourceUnavailable(code)
            raise CuratedSourceError(code)
        if result.item_root != expected_root or result.accepted_count != len(draft.items):
            raise CuratedSourceError("L3-M01-INTEGRITY-CONFLICT")
        return chain_route_root(chain, result.item_root)

    @staticmethod
    def request(route: MaterializationRouteV1, draft: CuratedPageDraft) -> CuratedWriteRequestV1:
        """The exact M01 write request of one route page (shared with the bundle path)."""
        receipt = route.reference_validation_receipt
        return CuratedWriteRequestV1(
            organization_id=route.organization_id,
            correlation_id=route.correlation_id,
            manifest_id=route.manifest_id,
            manifest_version=route.manifest_version,
            manifest_checksum=route.manifest_checksum,
            scope_key=route.scope_key,
            group_kind=cast(
                Literal[
                    "NORMALIZED_RECORDS",
                    "NORMALIZED_TEXT",
                    "ENTITY_RESOLUTION",
                    "SEMANTIC_ARTIFACTS",
                ],
                route.group_kind,
            ),
            artifact_id=route.artifact_id,
            artifact_version=route.artifact_version,
            artifact_checksum=route.artifact_checksum,
            producer_module=cast(Literal["L2-M04", "L2-M05", "L2-M06"], route.producer_module),
            page_key=draft.page_key,
            page_number=draft.page_number,
            page_checksum=draft.page_checksum,
            expected_item_count=len(draft.items),
            idempotency_key=f"{route.route_id}:{draft.page_key}",
            reference_validation_receipt=ReferenceValidationReceiptV1(
                receipt_id=receipt.receipt_id,
                receipt_checksum=receipt.receipt_checksum,
                reference_set_root=receipt.reference_set_root,
            ),
            items=draft.items,
            member_output_refs=draft.member_output_refs,
        )

    def _acknowledge(
        self, route: MaterializationRouteV1, page: tuple[int, str, int] | None
    ) -> None:
        if page is not None:
            number, chained, count = page
            self._authority.acknowledge(
                route, page_number=number, item_root=chained, item_count=count
            )

    @staticmethod
    def _failed(
        route: MaterializationRouteV1,
        status: RunStatus,
        code: str,
        pages: int,
        items: int,
        skipped: int,
    ) -> CuratedRouteRun:
        result = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M01",
            attempt=route.attempt,
            state="FAILED_INTEGRITY" if status == "FAILED_INTEGRITY" else "FAILED_RETRYABLE",
            safe_error_code=code[:128],
        )
        return CuratedRouteRun(status, route.route_id, pages, items, skipped, result, code)


class MaterializeCuratedBundle:
    """Materialize many single-page SEMANTIC_ARTIFACTS routes of one job in a few transactions.

    Each route keeps its own M04 row and result. The bundle reads its M06 artifacts in bulk,
    skips M05 relation projections, carries unchanged artifacts of an activated manifest,
    registers every reference once and writes all pages in one M01 transaction. If any of that
    fails, every route still without an outcome runs through the exact single-route path, so a
    bundle can only be faster, never different.
    """

    def __init__(
        self,
        single: MaterializeCuratedRoute,
        source: Any,
        authority: RouteAuthority,
        *,
        write_many: Callable[[Sequence[CuratedWriteRequestV1]], Sequence[Any]],
        carry_many: Callable[
            [Sequence[MaterializationRouteV1]], dict[str, tuple[tuple[int, str], ...]]
        ]
        | None = None,
    ) -> None:
        self._single = single
        self._source = source
        self._authority = authority
        self._write_many = write_many
        self._carry_many = carry_many

    def execute(self, routes: Sequence[MaterializationRouteV1]) -> list[CuratedRouteRun]:
        runs: dict[str, CuratedRouteRun] = {}
        bundled = [
            route
            for route in routes
            if route.target_module == "L3-M01" and route.group_kind == "SEMANTIC_ARTIFACTS"
        ]
        for route in routes:
            if route not in bundled:
                runs[route.route_id] = self._single.execute(route)
        seed = RouteCheckpointV1.start().chain_root
        try:
            carried = self._carry_many(bundled) if self._carry_many and bundled else {}
            for route in bundled:
                pages = carried.get(route.route_id)
                if pages is not None:
                    chain, items = seed, 0
                    for count, page_root in pages:
                        chain, items = chain_route_root(chain, page_root), items + count
                    runs[route.route_id] = MaterializeCuratedRoute._verified(
                        route, len(pages), items, 0, chain, carried=True
                    )
            rest = [route for route in bundled if route.route_id not in runs]
            drafts = self._source.semantic_bundle(rest) if rest else {}
            writes: list[tuple[MaterializationRouteV1, CuratedPageDraft]] = []
            for route in rest:
                draft = drafts.get(route.route_id)
                if isinstance(draft, CuratedSourceError):
                    runs[route.route_id] = MaterializeCuratedRoute._failed(
                        route, "FAILED_INTEGRITY", draft.code, 0, 0, 0
                    )
                elif isinstance(draft, CuratedSourceUnavailable) or draft is None:
                    code = draft.code if draft is not None else "L3-M01-RETRYABLE-STORE"
                    runs[route.route_id] = MaterializeCuratedRoute._failed(
                        route, "FAILED_RETRYABLE", code, 0, 0, 0
                    )
                elif not draft.items:  # e.g. a skipped L2-M05 relation projection
                    runs[route.route_id] = MaterializeCuratedRoute._verified(
                        route, 0, 0, draft.skipped_items, seed
                    )
                else:
                    writes.append((route, draft))
            if writes:
                self._register(writes)
                requests = [MaterializeCuratedRoute.request(route, d) for route, d in writes]
                outcomes = self._write_many(requests)
                for (route, draft), outcome in zip(writes, outcomes, strict=True):
                    expected = canonical_root(
                        [item.model_dump(mode="json") for item in draft.items]
                    )
                    if outcome.item_root != expected or outcome.accepted_count != len(draft.items):
                        raise CuratedSourceError("L3-M01-INTEGRITY-CONFLICT")
                    runs[route.route_id] = MaterializeCuratedRoute._verified(
                        route,
                        1,
                        len(draft.items),
                        draft.skipped_items,
                        chain_route_root(seed, outcome.item_root),
                    )
        except Exception:
            LOGGER.warning("l3_m01_bundle_fallback routes=%s", len(bundled), exc_info=True)
            for route in bundled:
                if route.route_id not in runs or runs[route.route_id].status != "COMPLETED":
                    runs[route.route_id] = self._single.execute(route)
        return [runs[route.route_id] for route in routes]

    def _register(self, writes: Sequence[tuple[MaterializationRouteV1, CuratedPageDraft]]) -> None:
        merged: dict[str, tuple[MaterializationRouteV1, dict[str, set[str]]]] = {}
        for route, draft in writes:
            receipt = route.reference_validation_receipt
            key = f"{route.organization_id}|{receipt.receipt_id}|{receipt.receipt_checksum}"
            _, kinds = merged.setdefault(key, (route, {}))
            for kind, values in page_references(draft.items).items():
                kinds.setdefault(kind, set()).update(values)
        for route, kinds in merged.values():
            self._authority.register_references(
                route, {kind: tuple(sorted(values)) for kind, values in kinds.items()}
            )


__all__ = [
    "CuratedRouteRun",
    "MaterializeCuratedBundle",
    "MaterializeCuratedRoute",
    "page_references",
]
