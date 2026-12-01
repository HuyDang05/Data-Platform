"""``NormalizationBatchReaderV2`` for L3-M01: sealed V1 pages plus M04-owned curated bindings.

M04 owns classification. Every binding uses the same policy the M07 chunking view applies today:
``INTERNAL`` bound to the output's ``ACCESS_POLICY`` reference. Each field cites itself (the
normalized field carries its raw evidence) and each document element cites its citation locator,
so Layer 3 never has to invent a classification or a locator.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.outputs import (
    NormalizedArtifactV1,
)

from ...public.v2.outputs import (
    CuratedOutputBindingV2,
    DocumentLocatorBindingV2,
    FieldClassificationBindingV2,
    NormalizationBatchPageV2,
)
from ...public.v2.reader import NormalizationBatchReadRequestV2
from .read_chunking_input_v2 import access_policy_ref

CURATED_CLASSIFICATION: Literal["INTERNAL"] = "INTERNAL"
_CURSOR_PREFIX = "l3m01p"


def field_exact_ref(output: Any, field: Any) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_FIELD",
        organization_id=output.organization_id,
        object_id=field.field_id,
        version=output.output_version,
        schema_name="data-platform.l2.m04.normalized-field",
        schema_version="1.0",
        checksum=field.field_checksum,
    )


def citation_locator_ref(output: NormalizedArtifactV1, element: Any) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="CITATION_LOCATOR",
        organization_id=output.organization_id,
        object_id=str(element.citation_locator_id),
        version=output.output_version,
        schema_name="data-platform.l2.m04.citation-locator",
        schema_version="1.0",
        checksum=element.element_checksum,
    )


def curated_binding(
    output: Any, *, batch_id: Any, batch_version: int, root_checksum: str
) -> CuratedOutputBindingV2:
    access = access_policy_ref(output)
    seen: set[str] = set()
    fields: list[FieldClassificationBindingV2] = []
    for field in output.fields:
        if field.canonical_path in seen:
            continue
        seen.add(field.canonical_path)
        fields.append(
            FieldClassificationBindingV2(
                canonical_path=field.canonical_path,
                classification=CURATED_CLASSIFICATION,
                classification_binding_ref=access,
                evidence_refs=(field_exact_ref(output, field),),
                field_checksum=field.field_checksum,
            )
        )
    asset_id = output.input_binding.source.asset_id
    locators: tuple[DocumentLocatorBindingV2, ...] = ()
    if isinstance(output, NormalizedArtifactV1):
        locators = tuple(
            DocumentLocatorBindingV2(
                document_element_id=element.document_element_id,
                source_asset_id=asset_id,
                citation_locator_ref=citation_locator_ref(output, element),
                reading_order=element.reading_order,
            )
            for element in output.elements
        )
    return CuratedOutputBindingV2(
        organization_id=output.organization_id,
        output_id=output.output_id,
        output_version=output.output_version,
        output_checksum=output.output_checksum,
        batch_id=batch_id,
        batch_version=batch_version,
        batch_root_checksum=root_checksum,
        source_asset_id=asset_id,
        field_classifications=tuple(fields),
        document_locators=locators,
    )


def _split_cursor(cursor: str | None) -> tuple[int, str | None]:
    if cursor is None:
        return 1, None
    prefix, separator, rest = cursor.partition(":")
    number = prefix.removeprefix(_CURSOR_PREFIX)
    if not separator or not prefix.startswith(_CURSOR_PREFIX) or not number.isdigit():
        raise NormalizationError("L2-M04-NOT-FOUND")
    return int(number), rest or None


class ReadCuratedBatchPage:
    """Exact, tenant-checked curated projection of one sealed batch page."""

    def __init__(
        self, read_page: Callable[[NormalizationBatchReadRequestV1], NormalizationBatchPageV1]
    ) -> None:
        self._read_page = read_page

    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2:
        if request.consumer_module != "L3-M01":
            raise NormalizationError("L2-M04-NOT-FOUND")
        number, inner = _split_cursor(request.cursor)
        page = self._read_page(
            NormalizationBatchReadRequestV1(
                organization_id=request.organization_id,
                consumer_module="L3-M01",
                batch_id=request.batch_id,
                root_checksum=request.root_checksum,
                cursor=inner,
                page_size=request.page_size,
            )
        )
        if page.organization_id != request.organization_id or page.batch_id != request.batch_id:
            raise NormalizationError("L2-M04-NOT-FOUND")
        next_cursor = (
            None if page.next_cursor is None else f"{_CURSOR_PREFIX}{number + 1}:{page.next_cursor}"
        )
        if next_cursor is not None and len(next_cursor) > 4096:
            raise NormalizationError("L2-M04-NOT-FOUND")
        return NormalizationBatchPageV2(
            organization_id=page.organization_id,
            batch_id=page.batch_id,
            batch_version=request.batch_version,
            root_checksum=page.root_checksum,
            page_number=number,
            outputs=page.outputs,
            next_cursor=next_cursor,
            page_checksum=page.page_checksum,
            curated_bindings=tuple(
                curated_binding(
                    output,
                    batch_id=page.batch_id,
                    batch_version=request.batch_version,
                    root_checksum=page.root_checksum,
                )
                for output in page.outputs
            ),
        )


__all__ = [
    "CURATED_CLASSIFICATION",
    "ReadCuratedBatchPage",
    "citation_locator_ref",
    "curated_binding",
    "field_exact_ref",
]
