from datetime import UTC, datetime, timedelta

from data_platform.layer2_processing.m07_chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.embedding import (
    FakeEmbeddingProvider,
)
from data_platform.layer2_processing.m07_chunking_embedding.ports.embedding import ProviderBatch


def test_fake_is_explicit() -> None:
    fake = FakeEmbeddingProvider(4)
    batch = ProviderBatch(
        "r",
        fake.fingerprint,
        (EmbeddingRequestItem("i", "h", 1, 1),),
        datetime.now(UTC) + timedelta(seconds=10),
    )
    assert len(fake.embed(batch).items[0].vector or ()) == 4
    assert fake.capability().execution_kind == "TEST_FAKE"
