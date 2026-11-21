"""Materialize one exact M04 route into M01 pages and report the outcome to M04.

Every page is idempotent (identity + checksum + canonical root). A run resumes after the last page
M04 acknowledged and folds each newly committed page root into the route progress chain, which is
the acknowledged checkpoint root; the final chain value is the route result root. A crash between
the store commit and the acknowledgment replays that page as UNCHANGED.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, cast

from data_platform.layer3.curated_store.domain.integrity import canonical_root
from data_platform.layer3.curated_store.ports.route_sources import (
    CuratedPageDraft,
    CuratedPageSource,
    CuratedSourceError,
    CuratedSourceUnavailable,
    RouteAuthority,
)
from data_platform.layer3.curated_store.public.v1 import (
    CuratedWritePortV1,
    CuratedWriteRequestV1,
    ReferenceValidationReceiptV1,
)
from data_platform.layer3.metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteResultV1,
    chain_route_root,
)

RunStatus = Literal["COMPLETED", "PARTIAL", "FAILED_RETRYABLE", "FAILED_INTEGRITY"]
_CURATED_GROUPS = {
    "NORMALIZED_RECORDS",
    "NORMALIZED_TEXT",
    "ENTITY_RESOLUTION",
    "SEMANTIC_ARTIFACTS",
}


@dataclass(frozen=True, slots=True)
class CuratedRouteRun:
    status: RunStatus
    route_id: str
    pages: int
    item_count: int
    skipped_items: int
    result: RouteResultV1 | None = None
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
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
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0 < deadline_seconds <= 120:
            raise ValueError("invalid curated route deadline")
        self._source = source
        self._writer = writer
        self._authority = authority
        self._deadline = deadline_seconds
        self._monotonic = monotonic

    def execute(self, route: MaterializationRouteV1) -> CuratedRouteRun:
        if route.target_module != "L3-M01" or route.group_kind not in _CURATED_GROUPS:
            return self._failed(route, "FAILED_INTEGRITY", "L3-M01-ROUTE-NOT-CURATED", 0, 0, 0)
        # Reading the source and skipping committed pages never consumes the write budget,
        # and every run commits at least one new page, so a route always progresses.
        started: float | None = None
        pages = items = skipped = 0
        try:
            progress = self._authority.checkpoint(route)
            chain, items = progress.chain_root, progress.item_count
            for draft in self._source.pages(route):
                if draft.page_number <= progress.last_page:
                    continue  # committed and acknowledged by an earlier run of this route
                now = self._monotonic()
                if started is None:
                    started = now  # the write budget starts at the first new page of this run
                elif now - started > self._deadline:
                    return CuratedRouteRun("PARTIAL", route.route_id, pages, items, skipped)
                skipped += draft.skipped_items
                if not draft.items:
                    continue
                chain = self._write(route, draft, chain)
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
        except Exception:
            return self._failed(
                route, "FAILED_RETRYABLE", "L3-M01-RETRYABLE-STORE", pages, items, skipped
            )
        result = RouteResultV1(
            organization_id=route.organization_id,
            route_id=route.route_id,
            store_module="L3-M01",
            attempt=route.attempt,
            state="VERIFIED",
            item_count=items,
            item_root=chain,
        )
        return CuratedRouteRun("COMPLETED", route.route_id, pages, items, skipped, result)

    def _write(self, route: MaterializationRouteV1, draft: CuratedPageDraft, chain: str) -> str:
        receipt = route.reference_validation_receipt
        request = CuratedWriteRequestV1(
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
        )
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
        chained = chain_route_root(chain, result.item_root)
        self._authority.acknowledge(
            route,
            page_number=draft.page_number,
            item_root=chained,
            item_count=len(draft.items),
        )
        return chained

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


__all__ = ["CuratedRouteRun", "MaterializeCuratedRoute", "page_references"]
