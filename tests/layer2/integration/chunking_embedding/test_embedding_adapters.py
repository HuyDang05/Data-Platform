from datetime import UTC, datetime, timedelta

from data_platform.layer2.chunking_embedding.domain.embeddings import EmbeddingRequestItem
from data_platform.layer2.chunking_embedding.infrastructure.embedding import (
    FakeEmbeddingProvider,
    LocalRuntimeEmbeddingProvider,
)
from data_platform.layer2.chunking_embedding.ports.embedding import ProviderBatch


def test_fake_is_explicit_and_local_missing_is_blocked() -> None:
    fake = FakeEmbeddingProvider(4)
    batch = ProviderBatch(
        "r",
        fake.fingerprint,
        (EmbeddingRequestItem("i", "h", 1, 1),),
        datetime.now(UTC) + timedelta(seconds=10),
    )
    assert len(fake.embed(batch).items[0].vector or ()) == 4
    assert fake.capability().execution_kind == "TEST_FAKE"
    assert (
        not LocalRuntimeEmbeddingProvider(None, profile_fingerprint="p", runtime_revision="r")
        .capability()
        .available
    )
