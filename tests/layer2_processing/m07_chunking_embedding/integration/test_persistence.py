from datetime import UTC, datetime

from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.repositories import (
    StoredEnvelope,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.unit_of_work import (
    InMemoryM07UnitOfWork,
)


def test_repository_uniqueness_and_cas() -> None:
    value = StoredEnvelope("org", "id", "agg", "RUNNING", "a" * 64, 0, 1, datetime.now(UTC))
    with InMemoryM07UnitOfWork() as uow:
        uow.sessions.add(value)
        updated = StoredEnvelope("org", "id", "agg", "RUNNING", "b" * 64, 1, 1, value.created_at)
        assert uow.sessions.compare_and_set("id", 0, updated)
        assert not uow.sessions.compare_and_set("id", 0, updated)
        uow.commit(1)
