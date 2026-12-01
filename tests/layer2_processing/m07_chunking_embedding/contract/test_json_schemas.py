import json

from data_platform.layer2_processing.m07_chunking_embedding.public.v1 import (
    ChunkPolicyV1,
    ChunkSetManifestV1,
    DocumentChunkV1,
    EmbeddingProfileV1,
    M07CapabilityV1,
    M07StepRequestV1,
    VectorShardReferenceV1,
)


def test_all_reviewed_m07_models_emit_json_schema() -> None:
    for model in (
        ChunkPolicyV1,
        ChunkSetManifestV1,
        DocumentChunkV1,
        EmbeddingProfileV1,
        M07CapabilityV1,
        M07StepRequestV1,
        VectorShardReferenceV1,
    ):
        schema = model.model_json_schema()
        assert schema["type"] == "object"
        json.dumps(schema)
