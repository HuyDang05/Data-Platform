from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from data_platform.layer5_management.m01_management_gateway.caching.run_read_cache import (
    BoundedMap,
    RunReadCache,
)

ORG = "org-a"
RUN_A, RUN_B, SNAPSHOT = UUID(int=1), UUID(int=2), UUID(int=9)
STAMP = datetime(2026, 11, 26, tzinfo=UTC)


class Store:
    """Counts the expensive reads; ``revision`` plays the compare-and-set counter."""

    def __init__(self) -> None:
        self.revision = {RUN_A: 1, RUN_B: 1}
        self.step_loads: list[tuple[UUID, ...]] = []
        self.snapshot_loads = 0
        self.run_batches = 0

    def get_runs(self, org: str, run_ids: tuple[UUID, ...]) -> dict[UUID, str]:
        self.run_batches += 1
        return {run_id: f"run-{run_id.int}" for run_id in run_ids}

    def step_fingerprints(self, org: str, run_ids: tuple[UUID, ...]) -> dict[UUID, Any]:
        return {run_id: (1, self.revision[run_id], STAMP) for run_id in run_ids}

    def list_steps(self, org: str, run_id: UUID) -> tuple[str, ...]:
        self.step_loads.append((run_id,))
        return (f"step@{self.revision[run_id]}",)

    def list_steps_for_runs(self, org: str, run_ids: tuple[UUID, ...]) -> dict[UUID, Any]:
        self.step_loads.append(run_ids)
        return {run_id: (f"step@{self.revision[run_id]}",) for run_id in run_ids}

    def get_snapshot(self, org: str, snapshot_id: UUID) -> str:
        self.snapshot_loads += 1
        return "snapshot"


def test_steps_are_reused_until_their_fingerprint_changes() -> None:
    store, cache = Store(), RunReadCache()
    both = (RUN_A, RUN_B)

    first = cache.reader(store).list_steps_for_runs(ORG, both)
    assert cache.reader(store).list_steps_for_runs(ORG, both) == first
    assert store.step_loads == [both]

    store.revision[RUN_B] = 2  # one step of run B was written
    again = cache.reader(store).list_steps_for_runs(ORG, both)
    assert again == {RUN_A: ("step@1",), RUN_B: ("step@2",)}
    assert store.step_loads == [both, (RUN_B,)]


def test_prime_batches_run_reads_and_snapshots_load_once() -> None:
    store, cache = Store(), RunReadCache()
    reader = cache.reader(store)
    reader.prime(ORG, (RUN_A, RUN_B))
    assert [reader.get_run(ORG, RUN_A), reader.get_run(ORG, RUN_B)] == ["run-1", "run-2"]
    assert store.run_batches == 1
    assert reader.get_snapshot(ORG, SNAPSHOT) == "snapshot"
    assert cache.reader(store).get_snapshot(ORG, SNAPSHOT) == "snapshot"
    assert store.snapshot_loads == 1


def test_store_without_fingerprints_is_never_cached() -> None:
    class Plain:
        loads = 0

        def list_steps(self, org: str, run_id: UUID) -> tuple[str, ...]:
            self.loads += 1
            return ("step",)

    store, cache = Plain(), RunReadCache()
    cache.reader(store).list_steps(ORG, RUN_A)
    cache.reader(store).list_steps(ORG, RUN_A)
    assert store.loads == 2


def test_bounded_map_evicts_the_oldest_entry() -> None:
    items = BoundedMap(2)
    for key in ("a", "b", "c"):
        items.put(key, key)
    assert [items.get(key) for key in ("a", "b", "c")] == [None, "b", "c"]
