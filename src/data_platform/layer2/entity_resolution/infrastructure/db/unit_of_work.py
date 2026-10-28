from data_platform.layer2.entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
)


class InMemoryResolutionUnitOfWork:
    def __init__(self, store: InMemoryResolutionStore) -> None:
        self.store, self.committed = store, False

    def __enter__(self) -> "InMemoryResolutionUnitOfWork":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type:
            self.committed = False

    def commit(self) -> None:
        self.committed = True


class InMemoryResolutionUnitOfWorkFactory:
    def __init__(self, store: InMemoryResolutionStore | None = None) -> None:
        self.store = store or InMemoryResolutionStore()

    def __call__(self) -> InMemoryResolutionUnitOfWork:
        return InMemoryResolutionUnitOfWork(self.store)
