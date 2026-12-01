import threading
from typing import Any

import pytest

from data_platform.layer5_management.m01_management_gateway.caching.read_cache import (
    SingleFlightTtlCache,
)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_value_is_reused_within_ttl_and_recomputed_after() -> None:
    clock = Clock()
    cache: SingleFlightTtlCache[dict[str, int]] = SingleFlightTtlCache(3.0, clock=clock)
    calls = []

    def compute() -> dict[str, int]:
        calls.append(1)
        return {"n": len(calls)}

    assert cache.get_or_compute("k", compute) == {"n": 1}
    clock.now = 2.9
    assert cache.get_or_compute("k", compute) == {"n": 1}
    clock.now = 3.1
    assert cache.get_or_compute("k", compute) == {"n": 2}


def test_callers_receive_private_copies() -> None:
    cache: SingleFlightTtlCache[dict[str, list[int]]] = SingleFlightTtlCache(5.0)
    first = cache.get_or_compute("k", lambda: {"items": [1]})
    first["items"].append(2)
    assert cache.get_or_compute("k", lambda: {"items": [99]}) == {"items": [1]}


def test_zero_ttl_disables_caching() -> None:
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(0.0)
    values = iter(range(10))
    assert [cache.get_or_compute("k", lambda: next(values)) for _ in range(3)] == [0, 1, 2]


def test_concurrent_misses_share_one_computation() -> None:
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(5.0)
    started = threading.Event()
    release = threading.Event()
    calls: list[int] = []

    def compute() -> int:
        calls.append(1)
        started.set()
        release.wait(5)
        return 42

    results: list[int] = []
    threads = [
        threading.Thread(target=lambda: results.append(cache.get_or_compute("k", compute)))
        for _ in range(6)
    ]
    threads[0].start()
    assert started.wait(5)
    for thread in threads[1:]:
        thread.start()
    release.set()
    for thread in threads:
        thread.join(5)

    assert results == [42] * 6
    assert len(calls) == 1


def test_failure_is_shared_but_not_cached() -> None:
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(5.0)

    def boom() -> int:
        raise TimeoutError("db")

    with pytest.raises(TimeoutError):
        cache.get_or_compute("k", boom)
    assert cache.get_or_compute("k", lambda: 7) == 7


def test_invalidate_drops_values_and_discards_in_flight_result() -> None:
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(5.0)
    assert cache.get_or_compute("k", lambda: 1) == 1
    cache.invalidate()
    assert cache.get_or_compute("k", lambda: 2) == 2

    entered = threading.Event()
    release = threading.Event()
    out: dict[str, Any] = {}

    def slow() -> int:
        entered.set()
        release.wait(5)
        return 3

    leader = threading.Thread(target=lambda: out.setdefault("v", cache.get_or_compute("s", slow)))
    leader.start()
    assert entered.wait(5)
    cache.invalidate()  # a write happened while the computation was running
    release.set()
    leader.join(5)
    assert out["v"] == 3
    assert cache.get_or_compute("s", lambda: 4) == 4  # the stale result was not stored


def test_stale_value_is_served_while_one_background_refresh_runs() -> None:
    clock = Clock()
    jobs: list[Any] = []
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(
        3.0, stale_seconds=30.0, clock=clock, background=jobs.append
    )
    values = iter(range(1, 10))

    assert cache.get_or_compute("k", lambda: next(values)) == 1
    clock.now = 5.0  # past the TTL, inside the stale window
    assert cache.get_or_compute("k", lambda: next(values)) == 1
    assert cache.get_or_compute("k", lambda: next(values)) == 1
    assert len(jobs) == 1  # one refresh, however many readers

    jobs.pop()()  # the refresh completes
    assert cache.get_or_compute("k", lambda: next(values)) == 2


def test_failed_refresh_keeps_the_old_value_and_expired_values_compute_synchronously() -> None:
    clock = Clock()
    refreshes: list[int] = []

    def run_now(job: Any) -> None:
        refreshes.append(1)
        job()

    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(
        3.0, stale_seconds=30.0, clock=clock, background=run_now
    )
    assert cache.get_or_compute("k", lambda: 1) == 1
    clock.now = 5.0

    def boom() -> int:
        raise TimeoutError("db")

    assert cache.get_or_compute("k", boom) == 1  # refresh failed: logged, old value kept
    assert cache.get_or_compute("k", lambda: 3) == 1  # served stale, refreshed to 3
    assert cache.get_or_compute("k", lambda: 9) == 3  # fresh again
    clock.now = 40.0  # 35 s after the last refresh: too old to serve
    assert cache.get_or_compute("k", lambda: 4) == 4
    assert len(refreshes) == 2


def test_invalidate_forces_a_synchronous_fresh_read_even_inside_the_stale_window() -> None:
    clock = Clock()
    jobs: list[Any] = []
    cache: SingleFlightTtlCache[int] = SingleFlightTtlCache(
        3.0, stale_seconds=30.0, clock=clock, background=jobs.append
    )
    assert cache.get_or_compute("k", lambda: 1) == 1
    clock.now = 5.0
    cache.invalidate()  # a command ran
    assert cache.get_or_compute("k", lambda: 2) == 2
    assert jobs == []
