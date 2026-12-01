from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from data_platform.layer2_processing.m02_ingestion.public.v1 import BsonValueV1
from data_platform.layer5_management.m01_management_gateway.pipeline.normalized_output_preview import (
    project_output,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.upstream_source_preview import (
    UpstreamSourcePreview,
    bson_pointer,
    bson_to_json,
    text_change_kind,
)
from tests.layer5_management.m01_management_gateway.unit.test_normalized_output_preview import (
    _record,
)


def _document(**values: BsonValueV1) -> BsonValueV1:
    return BsonValueV1.model_validate(
        {
            "type": "DOCUMENT",
            "entries": [{"key": key, "value": value.model_dump()} for key, value in values.items()],
        }
    )


@pytest.mark.unit
def test_bson_rendering_and_pointer() -> None:
    document = _document(
        amount=BsonValueV1(type="INT32", value="600000"),
        address=_document(province=BsonValueV1(type="STRING", value="Hà Nội")),
        missing=BsonValueV1(type="NULL"),
    )

    assert bson_to_json(document) == {
        "amount": 600000,
        "address": {"province": "Hà Nội"},
        "missing": None,
    }
    pointed = bson_pointer(document, "/address/province")
    assert pointed is not None and pointed.value == "Hà Nội"
    assert bson_pointer(document, "/nope") is None


@pytest.mark.unit
def test_text_change_kind_explains_invisible_differences() -> None:
    assert text_change_kind("hồ sơ\n", "hồ sơ") == "WHITESPACE"
    assert text_change_kind("hô", "hô") == "UNICODE"
    assert text_change_kind("a", "b") == "CONTENT"
    assert text_change_kind("same", "same") is None


class FakeIngestion:
    def __init__(self, envelopes: list[Any]) -> None:
        self.envelopes = envelopes
        self.batches_read = 0

    def resolve_raw_collection_reference(self, request: Any) -> Any:
        return SimpleNamespace(
            root_reference_id=request.artifact.artifact_id, ordered_page_root_checksum="2" * 64
        )

    def read_raw_collection_page(self, request: Any) -> Any:
        descriptor = SimpleNamespace(
            record_count=len(self.envelopes),
            artifact=SimpleNamespace(artifact_id=request.root_reference_id),
            batch_checksum="2" * 64,
            manifest_id="00000000-0000-0000-0000-000000000016",
            manifest_version=1,
            asset_id="asset-b",
        )
        return SimpleNamespace(pages=(descriptor,), next_cursor=None)

    def read_raw_batch(self, request: Any) -> Any:
        self.batches_read += 1
        return SimpleNamespace(envelopes=self.envelopes)


@pytest.mark.unit
def test_enrich_pairs_raw_values_by_record_id() -> None:
    output = _record(0)
    upstream = output.input_binding.artifact.model_copy(
        update={"artifact_kind": "RAW_ENVELOPE_COLLECTION"}
    )
    output = output.model_copy(
        update={"input_binding": output.input_binding.model_copy(update={"artifact": upstream})}
    )
    raw = _document(src_name=BsonValueV1(type="STRING", value="  Khách 0 "))
    ingestion = FakeIngestion(
        [
            SimpleNamespace(record_id="unrelated", raw_document=_document()),
            SimpleNamespace(record_id=output.source_record_id, raw_document=raw),
        ]
    )
    view = project_output(output, 0)

    UpstreamSourcePreview(ingestion, None).enrich("org-a", [output], [view], 0)

    by_path = {field["canonical_path"]: field for field in view["fields"]}
    assert view["source_available"] is True
    assert view["source_document"] == {"src_name": "  Khách 0 "}
    assert by_path["/name"]["source_value"] == "  Khách 0 "
    assert by_path["/name"]["change"] == "TRANSFORMED"
    assert by_path["/email"]["change"] == "ABSENT_IN_SOURCE"
    assert ingestion.batches_read == 1
