"""Short-lived single-flight cache for expensive management read projections.

The Control Plane opens one screen with several concurrent requests that all derive from the same
Layer 2 projections (runs, overview, readiness, progress...).  Each derivation needs several round
trips to the operational database.  This cache lets concurrent callers share one computation and
lets repeated polls reuse it:

* younger than ``ttl_seconds``: the value is returned as is;
* younger than ``stale_seconds``: the value is returned immediately and **one** background
  refresh starts (stale-while-revalidate), so a polling screen never waits for the database;
* older, or after :meth:`invalidate` (any command): the caller computes synchronously.

A TTL of zero disables caching entirely (every call computes).  Failures are never cached.
"""

from __future__ import annotations

import copy
import logging
import threading
import time
from collections.abc import Callable, Hashable
from dataclasses import dataclass, field
from typing import Any, cast

_LOG = logging.getLogger(__name__)


@dataclass(slots=True)
class _Flight:
    done: threading.Event = field(default_factory=threading.Event)
    value: Any = None
    error: BaseException | None = None


def _daemon_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="management-read-refresh", daemon=True).start()


class SingleFlightTtlCache[T]:
    """Thread-safe TTL cache where concurrent misses on one key share a single computation."""

    def __init__(
        self,
        ttl_seconds: float,
        *,
        stale_seconds: float = 0.0,
        clock: Callable[[], float] = time.monotonic,
        copier: Callable[[T], T] = copy.deepcopy,
        background: Callable[[Callable[[], None]], None] = _daemon_thread,
    ) -> None:
        self._copy = copier
        self._ttl = max(0.0, ttl_seconds)
        self._stale = max(self._ttl, stale_seconds)
        self._clock = clock
        self._background = background
        self._lock = threading.Lock()
        self._entries: dict[Hashable, tuple[float, T]] = {}
        self._inflight: dict[Hashable, _Flight] = {}
        self._generation = 0

    @property
    def enabled(self) -> bool:
        return self._ttl > 0

    def invalidate(self) -> None:
        """Drop every cached value; computations already running will not be stored."""
        with self._lock:
            self._entries.clear()
            self._inflight.clear()  # callers after a write must not join a pre-write computation
            self._generation += 1

    def get_or_compute(self, key: Hashable, compute: Callable[[], T]) -> T:
        """Return a private copy of the cached or freshly computed value for ``key``."""
        if not self.enabled:
            return compute()
        with self._lock:
            entry = self._entries.get(key)
            age = None if entry is None else self._clock() - entry[0]
            flight = self._inflight.get(key)
            generation = self._generation
            if entry is not None and age is not None and age < self._ttl:
                return self._copy(entry[1])
            serve_stale = entry is not None and age is not None and age < self._stale
            start_flight = flight is None
            if start_flight:
                flight = self._inflight[key] = _Flight()
        assert flight is not None  # noqa: S101 - assigned above under the lock
        if serve_stale and entry is not None:
            if start_flight:
                refresh = flight

                def job() -> None:
                    self._compute(key, compute, refresh, generation, False)

                self._background(job)
            return self._copy(entry[1])
        if not start_flight:
            flight.done.wait()
            if flight.error is not None:
                raise flight.error
            return self._copy(cast(T, flight.value))
        return self._copy(self._compute(key, compute, flight, generation, True))

    def _compute(
        self,
        key: Hashable,
        compute: Callable[[], T],
        flight: _Flight,
        generation: int,
        raise_errors: bool,
    ) -> T:
        try:
            value = compute()
        except BaseException as error:
            flight.error = error
            if raise_errors:
                raise
            # A failed background refresh keeps serving the old value until it goes stale.
            _LOG.warning("management read refresh failed: %s", type(error).__name__)
            return cast(T, None)
        else:
            flight.value = value
            with self._lock:
                if generation == self._generation:
                    self._entries[key] = (self._clock(), value)
            return value
        finally:
            with self._lock:
                if self._inflight.get(key) is flight:
                    del self._inflight[key]
            flight.done.set()
