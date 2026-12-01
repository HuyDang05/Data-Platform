from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
)
from data_platform.layer2_processing.m07_chunking_embedding.domain.sessions import ChunkSet
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.embedding.fake import (
    FakeEmbeddingProvider,
)
from data_platform.layer2_processing.m07_chunking_embedding.ports.embedding import ProviderBatch


def test_document_to_fake_embedding_is_intermediate_not_final() -> None:
    provider = FakeEmbeddingProvider(4)
    response = provider.embed(
        ProviderBatch(
            "request",
            provider.fingerprint,
            (EmbeddingRequestItem("chunk", "h", 3, 12),),
            datetime.now(UTC) + timedelta(seconds=30),
        )
    )
    assert response.items[0].item_id == "chunk"
    ready = ChunkSet("set", 1).ready(all_chunks_terminal=True, citations_valid=True)
    with pytest.raises(ValueError):
        ready.commit(
            required_embeddings_complete=True, staging_receipts_valid=True, real_execution=False
        )
