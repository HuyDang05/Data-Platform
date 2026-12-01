"""Authorized content read of exact chunks: masked text spans that came from the source document.

Order: authorize + pin visibility (same as search) → load only visible CHUNK members → drop keys
whose classification exceeds the grant or whose citation checksum differs from the caller's hit →
verify the stored text checksum → project the citation map's ``SOURCE``/``MASK_TOKEN`` segments as
exact code-point spans of the masked rendering (generated labels/separators are never quotable).
"""

from __future__ import annotations

from contextlib import suppress
from hashlib import sha256
from typing import Any, Literal, cast

from data_platform.layer3_storage.m02_vector_index.application.search_common import SearchContext
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    SEARCH_ERROR_CODES,
    IntegrityConflict,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.domain.identities import ChunkKey
from data_platform.layer3_storage.m02_vector_index.ports import AuditEvent, ChunkContentRow
from data_platform.layer3_storage.m02_vector_index.public.v1.content import (
    ChunkContentErrorV1,
    ChunkContentKeyV1,
    ChunkContentRequestV1,
    ChunkContentResultV1,
    ChunkContentV1,
    ContentErrorCode,
    SourceSegmentV1,
)

_QUOTABLE = ("SOURCE", "MASK_TOKEN")
_CONTENT_ERRORS = frozenset(
    {
        "L3-M02-FORBIDDEN",
        "L3-M02-TENANT-MISMATCH",
        "L3-M02-VISIBILITY-MISMATCH",
        "L3-M02-QUERY-INVALID",
        "L3-M02-NOT-READY",
        "L3-M02-RETRYABLE-STORE",
    }
)


def _segments(citation_map: dict[str, Any]) -> list[tuple[int, int, str, str | None]]:
    """Stored segments are ``[start, end, kind, source_span_ref]`` (or the equivalent object)."""
    parsed: list[tuple[int, int, str, str | None]] = []
    for item in citation_map.get("segments") or ():
        if isinstance(item, dict):
            start, end = item["render_start_cp"], item["render_end_cp_exclusive"]
            kind, ref = item["kind"], item.get("source_span_ref")
        else:
            start, end, kind, ref = item
        if isinstance(ref, dict):
            ref = ref.get("object_id")
        parsed.append((int(start), int(end), str(kind), None if ref is None else str(ref)))
    return parsed


def project_content(row: ChunkContentRow, budget: int) -> ChunkContentV1:
    text = row.text_masked
    if sha256(text.encode("utf-8")).hexdigest() != row.text_checksum:
        raise IntegrityConflict("stored chunk text differs from its checksum")
    citation = row.citation_map
    if citation.get("rendered_text_checksum") not in (None, row.text_checksum):
        raise IntegrityConflict("citation map was rendered from another text")
    segments: list[SourceSegmentV1] = []
    remaining, truncated = budget, False
    for start, end, kind, ref in _segments(citation):
        if kind not in _QUOTABLE or ref is None:
            continue
        if end > len(text) or start >= end:
            raise IntegrityConflict("citation segment is outside the rendered text")
        if remaining <= 0:
            truncated = True
            break
        cut = min(end, start + remaining)
        truncated = truncated or cut < end
        segments.append(
            SourceSegmentV1(
                start_cp=start,
                end_cp_exclusive=cut,
                kind=cast(Literal["SOURCE", "MASK_TOKEN"], kind),
                source_span_ref=ref,
                text=text[start:cut],
            )
        )
        remaining -= cut - start
    return ChunkContentV1(
        chunk_id=row.chunk_id,
        chunk_version=row.chunk_version,
        artifact_id=row.artifact_id,
        artifact_version=row.artifact_version,
        classification=cast(
            Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"], row.classification
        ),
        asset_id=row.asset_id,
        document_id=row.document_id,
        document_type=row.document_type,
        text_checksum=row.text_checksum,
        rendered_length_cp=len(text),
        citation_map_id=row.citation_map_id,
        citation_map_version=row.citation_map_version,
        citation_checksum=row.citation_checksum,
        segments=tuple(segments),
        truncated=truncated,
    )


class ReadChunkContent:
    def __init__(self, context: SearchContext) -> None:
        self._context = context

    def execute(self, request: ChunkContentRequestV1) -> ChunkContentResultV1:
        visibility = request.visibility
        try:
            grant, states = self._context.authorize_visibility(
                request.organization_id, request.authorization, visibility
            )
            keys = tuple(
                ChunkKey(request.organization_id, item.chunk_id, item.chunk_version)
                for item in request.chunks
            )
            rows = self._context.repository.load_chunk_content(
                request.organization_id,
                visibility.manifest_id,
                visibility.manifest_version,
                states,
                keys,
            )
            items: list[ChunkContentV1] = []
            unavailable: list[ChunkContentKeyV1] = []
            for wanted, key in zip(request.chunks, keys, strict=True):
                row = rows.get(key)
                if (
                    row is None
                    or row.classification not in grant.classifications
                    or row.citation_checksum != wanted.citation_checksum
                ):
                    # Indistinguishable on purpose: absent, hidden and stale look the same.
                    unavailable.append(wanted)
                    continue
                items.append(project_content(row, request.max_code_points_per_chunk))
            self._record(request, "OK", len(items))
            return ChunkContentResultV1(
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                status="OK",
                items=tuple(items),
                unavailable=tuple(unavailable),
            )
        except Exception as error:
            code = safe_code(error, SEARCH_ERROR_CODES)
            if code not in _CONTENT_ERRORS:
                code = "L3-M02-RETRYABLE-STORE"
            self._record(request, code, 0)
            status: Literal["DENIED", "NOT_READY", "FAILED"] = (
                "NOT_READY"
                if code == "L3-M02-NOT-READY"
                else "FAILED"
                if code in {"L3-M02-RETRYABLE-STORE", "L3-M02-QUERY-INVALID"}
                else "DENIED"
            )
            return ChunkContentResultV1(
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                status=status,
                error=ChunkContentErrorV1(
                    code=cast(ContentErrorCode, code),
                    retryable=code == "L3-M02-RETRYABLE-STORE",
                    safe_message="chunk content unavailable",
                ),
            )

    def _record(self, request: ChunkContentRequestV1, outcome: str, count: int) -> None:
        with suppress(Exception):  # audit failure never changes the answer
            self._context.audit.append(
                AuditEvent(
                    "VECTOR_CHUNK_CONTENT",
                    request.organization_id,
                    request.correlation_id,
                    outcome,
                    self._context.now(),
                    (("visibility", request.visibility.mode),),
                    (("requested", len(request.chunks)), ("returned", count)),
                )
            )


__all__ = ["ReadChunkContent", "project_content"]
