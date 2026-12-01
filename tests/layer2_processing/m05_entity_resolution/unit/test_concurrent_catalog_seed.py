from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError

from data_platform.layer2_processing.m05_entity_resolution.infrastructure.policy_catalog import (
    SqlResolutionPolicyCatalog,
    seed_development_resolution_catalog,
)


class RacingStore:
    """Simulates another worker inserting the same seed row first."""

    def __init__(self, winner: dict[tuple[str, str, str], Any]) -> None:
        self.winner = winner
        self.rows: dict[tuple[str, str, str], Any] = {}

    def list_collection(self, collection: str, organization_id: str, *, limit: int) -> tuple:
        del collection, organization_id, limit
        return ()

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        key = (collection, organization_id, object_id)
        if key in self.winner:
            raise IntegrityError("INSERT", {}, Exception("duplicate key"))
        self.rows[key] = value

    def get(self, collection: str, organization_id: str, object_id: str) -> Any:
        key = (collection, organization_id, object_id)
        return self.winner.get(key, self.rows.get(key))


class Uow:
    def __init__(self, store: RacingStore) -> None:
        self.store = store

    def __enter__(self) -> Uow:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def commit(self) -> None:
        return None


def _seed_rows() -> dict[tuple[str, str, str], Any]:
    recorder = RacingStore({})
    seed_development_resolution_catalog(SqlResolutionPolicyCatalog(lambda: Uow(recorder)), "*")
    return recorder.rows


@pytest.mark.unit
def test_identical_concurrent_seed_by_another_worker_is_accepted() -> None:
    rows = _seed_rows()
    store = RacingStore(dict(rows))

    seed_development_resolution_catalog(SqlResolutionPolicyCatalog(lambda: Uow(store)), "*")

    assert store.rows == {}


@pytest.mark.unit
def test_conflicting_concurrent_seed_is_still_rejected() -> None:
    rows = _seed_rows()
    key = next(key for key in rows if key[0] == "policy_assignments")
    store = RacingStore({key: {**rows[key], "source_trust_rank": 1}})

    with pytest.raises(IntegrityError):
        seed_development_resolution_catalog(SqlResolutionPolicyCatalog(lambda: Uow(store)), "*")
