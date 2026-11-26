"""Revision-checked cache of workflow data for management **read** projections.

Operator screens derive the same views from ~8 MB of workflow JSON (snapshots and step payloads)
many times per minute.  Two facts make reuse safe:

* a workflow snapshot is immutable (add-only), so it is loaded once;
* every step write is a compare-and-set that increments ``revision``, so the cheap fingerprint
  ``(count, sum(revision), max(updated_at))`` of a run tells whether its steps changed.

Only read paths may use :class:`RunReader`.  Commands keep the real store: a reader inside a
writing transaction could cache uncommitted rows.
"""

from __future__ import annotations

import threading
from collections.abc import Hashable
from typing import Any
from uuid import UUID


class BoundedMap:
    """Small thread-safe insertion-ordered map with a size cap."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._lock = threading.Lock()
        self._items: dict[Hashable, Any] = {}

    def get(self, key: Hashable) -> Any | None:
        with self._lock:
            return self._items.get(key)

    def put(self, key: Hashable, value: Any) -> None:
        with self._lock:
            self._items.pop(key, None)
            self._items[key] = value
            while len(self._items) > self._limit:
                del self._items[next(iter(self._items))]


class RunReadCache:
    """Process-wide storage shared by every :class:`RunReader`."""

    def __init__(self, *, snapshot_limit: int = 64, run_limit: int = 128) -> None:
        self.snapshots = BoundedMap(snapshot_limit)
        self.steps = BoundedMap(run_limit)

    def reader(self, store: Any) -> RunReader:
        return RunReader(store, self)


class RunReader:
    """Read-only view of one unit of work's store; unknown calls go to the store unchanged.

    Stores without the batched reads (in-memory twins) are simply not cached.
    """

    def __init__(self, store: Any, cache: RunReadCache) -> None:
        self._store = store
        self._cache = cache
        self._runs: dict[tuple[str, UUID], Any] = {}
        self._fingerprints: dict[tuple[str, UUID], Any] = {}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)

    def prime(self, organization_id: str, run_ids: tuple[UUID, ...]) -> None:
        """Fetch the runs and step fingerprints of a loop in two round trips."""
        read_runs = getattr(self._store, "get_runs", None)
        if callable(read_runs):
            found = read_runs(organization_id, run_ids)
            for run_id in run_ids:
                self._runs[(organization_id, run_id)] = found.get(run_id)
        self._load_fingerprints(organization_id, run_ids)

    def get_run(self, organization_id: str, run_id: UUID) -> Any:
        key = (organization_id, run_id)
        if key in self._runs:
            return self._runs[key]
        return self._store.get_run(organization_id, run_id)

    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> Any:
        key = (organization_id, snapshot_id)
        snapshot = self._cache.snapshots.get(key)
        if snapshot is None:
            snapshot = self._store.get_snapshot(organization_id, snapshot_id)
            if snapshot is not None:
                self._cache.snapshots.put(key, snapshot)
        return snapshot

    def get_snapshots(
        self, organization_id: str, snapshot_ids: tuple[UUID, ...]
    ) -> dict[UUID, Any]:
        found: dict[UUID, Any] = {}
        for snapshot_id in snapshot_ids:
            cached = self._cache.snapshots.get((organization_id, snapshot_id))
            if cached is not None:
                found[snapshot_id] = cached
        missing = tuple(item for item in snapshot_ids if item not in found)
        if missing:
            loaded = self._store.get_snapshots(organization_id, missing)
            for snapshot_id, snapshot in loaded.items():
                self._cache.snapshots.put((organization_id, snapshot_id), snapshot)
            found.update(loaded)
        return found

    def list_steps(self, organization_id: str, run_id: UUID) -> tuple[Any, ...]:
        return self.list_steps_for_runs(organization_id, (run_id,)).get(run_id, ())

    def list_steps_for_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[Any, ...]]:
        # Fingerprints are read *before* the rows: a concurrent write can only make the stored
        # pair look older than its rows, which forces one extra reload, never a stale result.
        self._load_fingerprints(organization_id, run_ids)
        result: dict[UUID, tuple[Any, ...]] = {}
        stale: list[UUID] = []
        for run_id in run_ids:
            fingerprint = self._fingerprints.get((organization_id, run_id))
            cached = self._cache.steps.get((organization_id, run_id))
            if fingerprint is not None and cached is not None and cached[0] == fingerprint:
                result[run_id] = cached[1]
            else:
                stale.append(run_id)
        if stale:
            if len(stale) == 1:
                loaded = {stale[0]: tuple(self._store.list_steps(organization_id, stale[0]))}
            else:
                loaded = self._store.list_steps_for_runs(organization_id, tuple(stale))
            for run_id in stale:
                steps = tuple(loaded.get(run_id, ()))
                fingerprint = self._fingerprints.get((organization_id, run_id))
                if fingerprint is not None:
                    self._cache.steps.put((organization_id, run_id), (fingerprint, steps))
                result[run_id] = steps
        return result

    def _load_fingerprints(self, organization_id: str, run_ids: tuple[UUID, ...]) -> None:
        read = getattr(self._store, "step_fingerprints", None)
        if not callable(read):
            return
        missing = tuple(
            run_id for run_id in run_ids if (organization_id, run_id) not in self._fingerprints
        )
        if not missing:
            return
        found = read(organization_id, missing)
        for run_id in missing:
            self._fingerprints[(organization_id, run_id)] = found.get(run_id)
