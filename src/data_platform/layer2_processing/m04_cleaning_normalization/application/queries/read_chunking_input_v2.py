"""Durable ordered M07 chunking view over M04-owned records.

The view is a projection of the sealed V1 batch pages: every document element
with text becomes one ordered ``NormalizedChunkingElementV2`` carrying its
structural role, heading path, exact evidence reference and the normalized
text (checksummed).  Nothing is recomputed; the batch root still binds the
read.  Structured records are not projected yet (M07 step 1 is documents only).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
    NormalizedArtifactV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.outputs import (
    DocumentElementKind,
)

from ...public.v2.outputs import (
    ChunkingSourceGranularity,
    ChunkingStructuralRole,
    NormalizedChunkingElementV2,
)
from ...public.v2.reader import ChunkingInputPageV2, ChunkingInputReadRequestV2
from ..authorization import require_organization

_ROLE = {
    DocumentElementKind.HEADING: ChunkingStructuralRole.HEADING,
    DocumentElementKind.PARAGRAPH: ChunkingStructuralRole.PARAGRAPH,
    DocumentElementKind.TEXT_BLOCK: ChunkingStructuralRole.PARAGRAPH,
    DocumentElementKind.TABLE_ROW: ChunkingStructuralRole.TABLE_ROW,
    DocumentElementKind.CELL: ChunkingStructuralRole.TABLE_ROW,
    DocumentElementKind.TABLE: ChunkingStructuralRole.PARAGRAPH,
}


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


def element_plain_text(element: Any) -> str:
    """The ``/text`` field of a normalized document element as plain text."""
    for item in element.fields:
        if item.canonical_path == "/text" and item.value is not None:
            value = item.value
            if str(value.kind) in {"ARRAY", "OBJECT"}:
                return ""
            text = value.value
            return text if isinstance(text, str) else ""
    return ""


def access_policy_ref(output: Any) -> ExactRefV1:
    """The M04 access/classification policy every downstream projection binds to."""
    binding = output.policy_binding
    return ExactRefV1(
        owner="L2-M04",
        kind="ACCESS_POLICY",
        organization_id=output.organization_id,
        object_id=binding.normalization_policy_id[:128],
        version=1,
        schema_name="data-platform.l2.m04.access-policy",
        schema_version="1.0",
        checksum=binding.binding_digest,
    )


def output_exact_ref(output: NormalizedArtifactV1) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_OUTPUT",
        organization_id=output.organization_id,
        object_id=output.output_id,
        version=output.output_version,
        schema_name="data-platform.l2.m04.normalized-output",
        schema_version="1.0",
        checksum=output.output_checksum,
    )


def element_exact_ref(output: NormalizedArtifactV1, element: Any) -> ExactRefV1:
    """Same identity M06 cites as evidence, so M07 can join the two views."""
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_DOCUMENT_ELEMENT",
        organization_id=output.organization_id,
        object_id=str(element.document_element_id),
        version=output.output_version,
        schema_name="data-platform.l2.m04.normalized-document-element",
        schema_version="1.0",
        checksum=element.element_checksum,
    )


def project_document(
    output: NormalizedArtifactV1, *, first_index: int
) -> list[NormalizedChunkingElementV2]:
    """Ordered chunking elements of one document artifact (text elements only)."""
    elements = sorted(output.elements, key=lambda item: item.reading_order)
    has_children = {item.parent_element_id for item in elements if item.parent_element_id}
    texts = {item.document_element_id: element_plain_text(item) for item in elements}
    access = access_policy_ref(output)
    projected: list[NormalizedChunkingElementV2] = []
    heading: tuple[str, ...] = ()
    for element in elements:
        text = texts[element.document_element_id]
        if not text.strip():
            continue
        kind = element.element_kind
        if kind == DocumentElementKind.TABLE and element.document_element_id in has_children:
            continue  # rows/cells carry the content
        if (
            kind == DocumentElementKind.CELL
            and element.parent_element_id is not None
            and texts.get(element.parent_element_id, "").strip()
        ):
            continue  # the row already carries the cell text
        if kind == DocumentElementKind.HEADING:
            heading = (text.strip()[:256],)
        projected.append(
            NormalizedChunkingElementV2(
                organization_id=output.organization_id,
                normalized_output_ref=output_exact_ref(output),
                element_id=str(element.document_element_id),
                ordered_index=first_index + len(projected),
                structural_role=_ROLE.get(kind, ChunkingStructuralRole.PARAGRAPH),
                section_path=heading,
                normalized_text_ref=(
                    f"m04-element-text:{output.output_id}:{element.document_element_id}"
                ),
                normalized_text_checksum=sha256(text.encode("utf-8")).hexdigest(),
                evidence_ref=element_exact_ref(output, element),
                source_granularity=(
                    ChunkingSourceGranularity.CELL
                    if kind == DocumentElementKind.CELL
                    else ChunkingSourceGranularity.ELEMENT
                ),
                access_policy_ref=access,
                sensitivity="INTERNAL",
                normalized_text=text,
                source_asset_id=output.input_binding.source.asset_id,
            )
        )
    return projected


def _page_checksum(elements: tuple[NormalizedChunkingElementV2, ...]) -> str:
    body = json.dumps(
        [item.model_dump(mode="json") for item in elements],
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return sha256(body.encode("utf-8")).hexdigest()


def _decode_cursor(cursor: str | None) -> tuple[str | None, int, int]:
    if cursor is None:
        return None, 0, 0
    try:
        value = json.loads(cursor)
        return value.get("c"), int(value["o"]), int(value["b"])
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise NormalizationError("L2-M04-INVALID-CURSOR", "NON_RETRYABLE") from error


def _encode_cursor(v1_cursor: str | None, offset: int, base: int) -> str:
    return json.dumps({"c": v1_cursor, "o": offset, "b": base}, separators=(",", ":"))


class ReadChunkingInput:
    """Authorized, root-bound chunking view of a sealed M04 batch."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, request: ChunkingInputReadRequestV2) -> ChunkingInputPageV2:
        if request.batch_version != 1:
            raise NormalizationError("L2-M04-NOT-FOUND", "NON_RETRYABLE")
        v1_cursor, offset, base = _decode_cursor(request.cursor)
        collected: list[NormalizedChunkingElementV2] = []
        next_cursor: str | None = None
        while True:
            with self._uow_factory() as uow:
                page = uow.store.read_page(
                    NormalizationBatchReadRequestV1(
                        organization_id=request.organization_id,
                        consumer_module="L2-M07",
                        batch_id=request.batch_id,
                        root_checksum=request.root_checksum,
                        cursor=v1_cursor,
                        page_size=500,
                    )
                )
            if page is None or page.root_checksum != request.root_checksum:
                raise NormalizationError("L2-M04-NOT-FOUND")
            require_organization(request.organization_id, page.organization_id)
            elements: list[NormalizedChunkingElementV2] = []
            for output in page.outputs:
                if isinstance(output, NormalizedArtifactV1):
                    elements.extend(
                        project_document(output, first_index=base - offset + len(elements))
                    )
            room = request.page_size - len(collected)
            taken = elements[offset : offset + room]
            collected.extend(taken)
            offset += len(taken)
            base += len(taken)
            if offset < len(elements):
                next_cursor = _encode_cursor(v1_cursor, offset, base)
                break
            if page.next_cursor is None:
                break
            v1_cursor, offset = page.next_cursor, 0
            if len(collected) >= request.page_size:
                next_cursor = _encode_cursor(v1_cursor, 0, base)
                break
        return read_chunking_input_v2(
            request,
            load_elements=lambda _: collected,
            page_checksum=_page_checksum,
            next_cursor=next_cursor,
        )


__all__ = [
    "ReadChunkingInput",
    "access_policy_ref",
    "element_exact_ref",
    "element_plain_text",
    "output_exact_ref",
    "project_document",
    "read_chunking_input_v2",
]
