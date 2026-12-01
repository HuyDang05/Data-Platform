from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries.read_chunking_input_v2 import (
    ReadChunkingInput,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.outputs import (
    NormalizedChunkingElementV2,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    ChunkingInputReadRequestV2,
)

ROOT = "3" * 64
BATCH = UUID(int=41)
BINDING = NormalizationInputBindingV1(
    organization_id="org-a",
    input_kind=InputKind.RAW_ENVELOPE_BATCH,
    artifact=ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=40),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="2" * 64,
    ),
    source={
        "source_id": UUID(int=20),
        "config_version_id": UUID(int=21),
        "manifest_id": UUID(int=22),
        "manifest_version": 2,
        "reference_id": UUID(int=23),
        "asset_id": "asset-pdf-1",
    },
    upstream_batch_checksum="2" * 64,
    input_binding_digest="b" * 64,
)
POLICY = PolicyBindingV1(
    normalization_policy_id="norm",
    normalization_policy_version="1.0",
    normalization_policy_checksum="c" * 64,
    mapping_policy_id="map",
    mapping_policy_version="1.0",
    mapping_policy_checksum="d" * 64,
    binding_digest="e" * 64,
)


def _field(text: str, index: int) -> NormalizedFieldV1:
    return NormalizedFieldV1(
        field_id=f"{index:064x}",
        canonical_path="/text",
        state=FieldState.VALID,
        value=NormalizedValueV1(kind=ValueKind.TEXT, value=text),
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=BINDING.artifact,
                source_identity="document",
                source_path="/text",
            ),
        ),
        mapping_rule_id="text",
        transformation_reason="POLICY_NORMALIZATION",
        field_checksum=f"{index + 2:064x}",
    )


def _document(
    output_index: int, texts: list[tuple[DocumentElementKind, str]]
) -> NormalizedArtifactV1:
    elements = tuple(
        NormalizedDocumentElementV1(
            document_element_id=UUID(int=output_index * 1000 + position),
            element_kind=kind,
            reading_order=position,
            citation_locator_id=UUID(int=output_index * 2000 + position),
            fields=(_field(text, output_index * 100 + position * 3),),
            element_checksum=f"{output_index * 1000 + position:064x}",
        )
        for position, (kind, text) in enumerate(texts, start=1)
    )
    return NormalizedArtifactV1(
        organization_id="org-a",
        run_id=UUID(int=2),
        step_run_id=UUID(int=7),
        output_id=f"{output_index:064x}",
        output_version=1,
        input_binding=BINDING,
        policy_binding=POLICY,
        completeness=Completeness.COMPLETE,
        fields=elements[0].fields,
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 18, tzinfo=UTC),
        output_checksum=f"{output_index + 7:064x}",
        document_version_id="8" * 64,
        elements=elements,
    )


class _Store:
    def __init__(self, pages: dict[str | None, NormalizationBatchPageV1]) -> None:
        self.pages = pages

    def read_page(self, request: Any) -> NormalizationBatchPageV1 | None:
        page = self.pages.get(request.cursor)
        return page if page is not None and page.root_checksum == request.root_checksum else None


def _uow(store: _Store) -> Any:
    class _Uow:
        def __enter__(self) -> Any:
            return SimpleNamespace(store=store)

        def __exit__(self, *args: object) -> None:
            return None

    return _Uow


def _page(
    outputs: tuple[NormalizedArtifactV1, ...], next_cursor: str | None
) -> NormalizationBatchPageV1:
    return NormalizationBatchPageV1(
        organization_id="org-a",
        batch_id=BATCH,
        root_checksum=ROOT,
        outputs=outputs,
        next_cursor=next_cursor,
        page_checksum="9" * 64,
    )


def _request(cursor: str | None = None, page_size: int = 100) -> ChunkingInputReadRequestV2:
    return ChunkingInputReadRequestV2(
        organization_id="org-a",
        batch_id=BATCH,
        batch_version=1,
        root_checksum=ROOT,
        cursor=cursor,
        page_size=page_size,
    )


@pytest.mark.unit
def test_document_elements_are_projected_in_order_with_text_and_evidence() -> None:
    document = _document(
        1,
        [
            (DocumentElementKind.HEADING, "Ghi chú hồ sơ"),
            (DocumentElementKind.TEXT_BLOCK, "Khách muốn đổi sang cỡ khác."),
            (DocumentElementKind.TEXT_BLOCK, "   "),
            (DocumentElementKind.PARAGRAPH, "Đơn QH-ORD-2026-000097."),
        ],
    )
    reader = ReadChunkingInput(_uow(_Store({None: _page((document,), None)})))
    page = reader(_request())

    assert [item.normalized_text for item in page.elements] == [
        "Ghi chú hồ sơ",
        "Khách muốn đổi sang cỡ khác.",
        "Đơn QH-ORD-2026-000097.",
    ]
    assert [item.ordered_index for item in page.elements] == [0, 1, 2]
    assert [item.structural_role.value for item in page.elements] == [
        "HEADING",
        "PARAGRAPH",
        "PARAGRAPH",
    ]
    first = page.elements[1]
    assert first.section_path == ("Ghi chú hồ sơ",)
    assert first.source_asset_id == "asset-pdf-1"
    assert (
        first.normalized_text_checksum
        == sha256("Khách muốn đổi sang cỡ khác.".encode()).hexdigest()
    )
    # Same identity M06 cites as evidence.
    assert first.evidence_ref.kind == "NORMALIZED_DOCUMENT_ELEMENT"
    assert first.evidence_ref.object_id == str(UUID(int=1002))
    assert page.next_cursor is None


@pytest.mark.unit
def test_cursor_pages_across_v1_pages_keep_a_global_order() -> None:
    first = _document(1, [(DocumentElementKind.TEXT_BLOCK, f"Dòng {i}") for i in range(5)])
    second = _document(2, [(DocumentElementKind.TEXT_BLOCK, f"Trang hai {i}") for i in range(4)])
    store = _Store({None: _page((first,), "p2"), "p2": _page((second,), None)})
    reader = ReadChunkingInput(_uow(store))

    seen: list[NormalizedChunkingElementV2] = []
    cursor: str | None = None
    while True:
        page = reader(_request(cursor, page_size=3))
        assert len(page.elements) <= 3
        seen.extend(page.elements)
        cursor = page.next_cursor
        if cursor is None:
            break
    assert [item.ordered_index for item in seen] == list(range(9))
    assert [item.normalized_text for item in seen][-1] == "Trang hai 3"


@pytest.mark.unit
def test_wrong_root_or_tampered_text_is_rejected() -> None:
    document = _document(1, [(DocumentElementKind.TEXT_BLOCK, "Nội dung")])
    reader = ReadChunkingInput(_uow(_Store({None: _page((document,), None)})))
    with pytest.raises(NormalizationError):
        reader(_request().model_copy(update={"root_checksum": "0" * 64}))
    element = reader(_request()).elements[0]
    with pytest.raises(ValueError):
        NormalizedChunkingElementV2.model_validate(
            {**element.model_dump(), "normalized_text": "Nội dung khác"}
        )
