from dataclasses import dataclass

import pytest

from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.repositories import (
    InMemorySemanticStore,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.unit_of_work import (
    InMemorySemanticUnitOfWorkFactory,
)


@dataclass(frozen=True)
class Item:
    value: str


def test_append_only_inbox_and_atomic_uow_are_idempotent() -> None:
    store = InMemorySemanticStore()
    factory = InMemorySemanticUnitOfWorkFactory(store)
    with factory() as uow:
        uow.store.append("command_inbox", "tenant", "command", Item("v1"))
        uow.store.append("command_inbox", "tenant", "command", Item("v1"))
        uow.commit()
        assert uow.committed
    with pytest.raises(ValueError, match="collision"):
        store.append("command_inbox", "tenant", "command", Item("v2"))
