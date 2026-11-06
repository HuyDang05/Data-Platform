"""Durable ordered M07 chunking view over M04-owned records."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from ...public.v2.outputs import NormalizedChunkingElementV2
from ...public.v2.reader import ChunkingInputPageV2, ChunkingInputReadRequestV2


def read_chunking_input_v2(
    request: ChunkingInputReadRequestV2,
    *,
    load_elements: Callable[[ChunkingInputReadRequestV2], Iterable[NormalizedChunkingElementV2]],
    page_checksum: Callable[[tuple[NormalizedChunkingElementV2, ...]], str],
    next_cursor: str | None = None,
) -> ChunkingInputPageV2:
    elements = tuple(load_elements(request))
    if len(elements) > request.page_size:
        raise ValueError("M04 chunking reader exceeded requested page size")
    if any(item.organization_id != request.organization_id for item in elements):
        raise ValueError("M04 chunking reader organization mismatch")
    ordered = tuple(sorted(elements, key=lambda item: (item.ordered_index, item.element_id)))
    if elements != ordered:
        raise ValueError("M04 chunking elements must be durably ordered")
    return ChunkingInputPageV2(
        organization_id=request.organization_id,
        batch_id=request.batch_id,
        batch_version=request.batch_version,
        root_checksum=request.root_checksum,
        elements=elements,
        next_cursor=next_cursor,
        page_checksum=page_checksum(elements),
    )


__all__ = ["read_chunking_input_v2"]
