"""M07 V1 stays byte/behavior compatible while V2 is added beside it."""

from __future__ import annotations

import pytest

import data_platform.layer2_processing.m07_chunking_embedding.public.v1 as v1
import data_platform.layer2_processing.m07_chunking_embedding.public.v2 as v2
from data_platform.layer2_processing.m07_chunking_embedding.public.v1.reader import (
    AuthorizedChunkEmbeddingReader,
    VectorPayloadHandleV1,
)

V1_EXPORTS = {
    "AuthorizedChunkEmbeddingReader",
    "ChunkCitationMapV1",
    "ChunkEmbeddingReaderV1",
    "ChunkPageV1",
    "ChunkSetManifestV1",
    "DocumentChunkV1",
    "EmbeddingDescriptorV1",
    "M07RegistryV1",
    "M07ServiceV1",
    "VectorRowBindingV1",
    "VectorShardReferenceV1",
}


@pytest.mark.contract
def test_v1_exports_and_protected_handle_semantics_are_unchanged() -> None:
    assert set(v1.__all__) >= V1_EXPORTS
    assert set(VectorPayloadHandleV1.model_fields) == {
        "organization_id",
        "payload_ref",
        "payload_checksum",
        "media_type",
    }
    assert "text" in v1.DocumentChunkV1.model_fields  # still a protected handle, never bytes
    reader = AuthorizedChunkEmbeddingReader(authorize=lambda *_: None, loaders={})
    assert not hasattr(reader, "open_masked_text")


@pytest.mark.contract
def test_v2_is_additive_and_keeps_the_review_bridge() -> None:
    assert {"AppliedReviewReceiptV2", "ApplyChunkReviewRequestV2"} <= set(v2.__all__)
    assert {
        "ChunkEmbeddingMaterializationReaderV2",
        "MaterializationRequestV2",
        "EmbeddingRowPageV2",
        "LexicalProfileMaterializationV2",
    } <= set(v2.__all__)
    assert not set(v1.__all__) & {name for name in v2.__all__ if name.endswith("V2")}


@pytest.mark.contract
def test_runtime_v1_search_is_still_composed_next_to_the_v2_reader() -> None:
    from tests.layer2_processing.m07_chunking_embedding.contract.materialization_fixtures import (
        build_m07_run,
    )

    run = build_m07_run()
    assert callable(run.runtime.search) and run.runtime.results is not None
    assert type(run.reader).__name__ == "AuthorizedMaterializationReaderV2"
