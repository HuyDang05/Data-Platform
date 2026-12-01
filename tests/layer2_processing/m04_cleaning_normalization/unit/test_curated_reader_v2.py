from uuid import UUID

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.application.queries import (
    ReadCuratedBatchPage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import DocumentElementKind
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    NormalizationBatchReadRequestV2,
)
from tests.layer3_storage.support.layer2_fixtures import ORG, V1PageStore, document, record

BATCH = UUID(int=41)
ROOT = "3" * 64


def _request(
    cursor: str | None = None, consumer: str = "L3-M01"
) -> NormalizationBatchReadRequestV2:
    return NormalizationBatchReadRequestV2(
        organization_id=ORG,
        consumer_module=consumer,  # type: ignore[arg-type]
        batch_id=BATCH,
        batch_version=1,
        root_checksum=ROOT,
        cursor=cursor,
        page_size=500,
    )


def test_curated_page_carries_m04_owned_classification_and_locators() -> None:
    store = V1PageStore(
        BATCH,
        ROOT,
        [
            (record(1),),
            (
                document(
                    2,
                    [
                        (DocumentElementKind.HEADING, "Title"),
                        (DocumentElementKind.PARAGRAPH, "Body"),
                    ],
                ),
            ),
        ],
    )
    reader = ReadCuratedBatchPage(store)
    first = reader.read_page(_request())
    assert first.page_number == 1 and first.next_cursor == "l3m01p2:c1"
    assert store.reads[0].consumer_module == "L3-M01" and store.reads[0].cursor is None
    binding = first.curated_bindings[0]
    assert binding.output_id == first.outputs[0].output_id
    assert binding.source_asset_id == "asset-mongo-1"
    assert {item.classification for item in binding.field_classifications} == {"INTERNAL"}
    assert {item.classification_binding_ref.kind for item in binding.field_classifications} == {
        "ACCESS_POLICY"
    }
    assert {
        item.classification_binding_ref.object_id for item in binding.field_classifications
    } == {"norm-policy"}
    assert [item.evidence_refs[0].object_id for item in binding.field_classifications] == [
        field.field_id for field in first.outputs[0].fields
    ]
    assert binding.document_locators == ()

    second = reader.read_page(_request(first.next_cursor))
    assert second.page_number == 2 and second.next_cursor is None
    assert store.reads[1].cursor == "c1"
    locators = second.curated_bindings[0].document_locators
    assert [item.reading_order for item in locators] == [1, 2]
    assert {item.citation_locator_ref.kind for item in locators} == {"CITATION_LOCATOR"}


def test_curated_reader_is_l3_m01_only_and_rejects_foreign_cursors() -> None:
    reader = ReadCuratedBatchPage(V1PageStore(BATCH, ROOT, [(record(1),)]))
    with pytest.raises(NormalizationError):
        reader.read_page(_request(consumer="L2-M08"))
    with pytest.raises(NormalizationError):
        reader.read_page(_request("not-ours"))
