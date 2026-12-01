"""Exact-root public adapters for the M04 chunking view and accepted M06 batches.

Both upstream modules are reached only through their public readers; every
page is re-checked here against the organization and the exact root the step
pinned, so a stale or foreign page can never enter a chunk set.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

ACCEPTED_BASES = frozenset({None, "MACHINE", "HUMAN_REVIEWED"})


class ExactUpstreamAdapter:
    """Root/tenant guard over one upstream reader (generic and M06 page shapes)."""

    def __init__(self, reader: Any, *, organization_id: str, expected_root: str) -> None:
        self._reader, self._organization_id, self._expected_root = (
            reader,
            organization_id,
            expected_root,
        )

    def _request_root(self, request: Any) -> str | None:
        return getattr(request, "root_checksum", None) or getattr(request, "collection_root", None)

    def read_page(self, request: Any) -> Any:
        if (
            request.organization_id != self._organization_id
            or self._request_root(request) != self._expected_root
        ):
            raise ValueError("upstream organization/root mismatch")
        page = self._reader.read_page(request)
        if page.organization_id != self._organization_id:
            raise ValueError("upstream page binding mismatch")
        page_root = getattr(page, "root_checksum", None)
        if page_root is not None and page_root != self._expected_root:
            raise ValueError("upstream page binding mismatch")
        return page

    def read_accepted_page(self, request: Any) -> Any:
        """Only accepted (machine or human-reviewed) references of a page.

        ``SemanticBatchPageV1`` carries exact references in ``items`` with a
        ``disposition``; the ``ACCEPTED_ONLY`` view is still filtered so a
        mislabelled page cannot leak review-required content.
        """
        page = self.read_page(request)
        if hasattr(page, "items"):
            items = tuple(
                item
                for item in page.items
                if item.disposition == "ACCEPTED"
                and getattr(item, "acceptance_basis", None) in ACCEPTED_BASES
            )
            return page.model_copy(update={"items": items})
        artifacts = tuple(
            item
            for item in page.artifacts
            if item.acceptance_state == "ACCEPTED"
            and getattr(item, "acceptance_basis", None) in ACCEPTED_BASES
        )
        return page.model_copy(update={"artifacts": artifacts})


class NormalizationChunkingAdapter:
    """M04 ``ChunkingInputReadRequestV2`` reader with an exact page binding check."""

    def __init__(self, read: Callable[[Any], Any]) -> None:
        self._read = read

    def read_chunking_page(self, request: Any) -> Any:
        page = self._read(request)
        if (
            page.organization_id != request.organization_id
            or page.batch_id != request.batch_id
            or page.root_checksum != request.root_checksum
        ):
            raise ValueError("M04 chunking page binding mismatch")
        return page


class SemanticBatchAdapter:
    """M06 public batch reader restricted to the M07 consumer view."""

    def __init__(self, reader: Any) -> None:
        self._reader = reader

    def resolve(self, request: Any) -> Any:
        reference = self._reader.resolve(request)
        if reference.collection_root != request.collection_root:
            raise ValueError("semantic batch binding mismatch")
        return reference

    def read_page(self, request: Any) -> Any:
        if request.view != "ACCEPTED_ONLY":
            raise PermissionError("M07 reads only the accepted semantic view")
        return ExactUpstreamAdapter(
            self._reader,
            organization_id=request.organization_id,
            expected_root=request.collection_root,
        ).read_accepted_page(request)

    def read_artifacts(self, organization_id: str, references: Sequence[Any]) -> tuple[Any, ...]:
        responses = tuple(self._reader.read_artifacts(organization_id, references))
        if len(responses) != len(references) or any(
            response.reference != reference
            for response, reference in zip(responses, references, strict=True)
        ):
            raise ValueError("semantic artifact binding mismatch")
        return responses

    def read_payloads(
        self, organization_id: str, payload_checksums: Sequence[str]
    ) -> dict[str, Any]:
        return dict(self._reader.read_payloads(organization_id, payload_checksums))


__all__ = [
    "ACCEPTED_BASES",
    "ExactUpstreamAdapter",
    "NormalizationChunkingAdapter",
    "SemanticBatchAdapter",
]
