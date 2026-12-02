"""Transactional coordination port: one unit of work per batch, step or store result."""

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

from ..domain.checkpoints import LeaseFence
from ..domain.jobs import EntryState, JobState
from ..domain.membership import HeadCandidate, MaterializedHead
from ..domain.receipts import MaterializationReceipt
from ..domain.reference_receipts import ReferenceReceipt
from ..domain.routing import (
    CoordinatedJob,
    EntryKey,
    EntryRecord,
    JobPhase,
    PlanBatch,
    RouteRecord,
    RouteState,
)


@dataclass(frozen=True, slots=True)
class ClaimedWork:
    job_id: str
    previous_state: JobState
    lease: LeaseFence


@dataclass(frozen=True, slots=True)
class OutboxEntry:
    event_id: str
    organization_id: str
    event_type: str
    aggregate_id: str
    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ResyncRequest:
    resync_id: str
    organization_id: str
    mode: str
    scope_key: str | None
    manifest_id: str | None


class CoordinationRepository(Protocol):
    # -- job lease -------------------------------------------------------------------
    def claim_work(self, owner: str, now: datetime, duration: timedelta) -> ClaimedWork | None: ...
    def hold_lease(
        self, job_id: str, lease: LeaseFence, now: datetime, duration: timedelta
    ) -> LeaseFence: ...
    def release_lease(self, job_id: str, lease: LeaseFence, now: datetime) -> None: ...
    def job_snapshot(self, job_id: str, *, for_update: bool = False) -> CoordinatedJob: ...
    def set_phase(
        self, job_id: str, phase: JobPhase, now: datetime, *, planned: bool = False
    ) -> None: ...
    def finish_job(
        self,
        job_id: str,
        state: JobState,
        phase: JobPhase,
        now: datetime,
        *,
        next_retry_at: datetime | None = None,
        safe_error_code: str | None = None,
    ) -> None: ...

    # -- planning --------------------------------------------------------------------
    def entry_page(
        self, job: CoordinatedJob, offset: int, limit: int
    ) -> tuple[EntryRecord, ...]: ...
    def save_plan(self, job: CoordinatedJob, plan: PlanBatch, now: datetime) -> None: ...
    def iter_reference_ids(self, job_id: str, kind: str | None = None) -> Iterator[str]: ...
    def save_reference_receipt(self, receipt: ReferenceReceipt, now: datetime) -> None: ...
    def get_reference_receipt(self, job_id: str) -> ReferenceReceipt | None: ...

    # -- dispatch and results --------------------------------------------------------
    def routes_in_state(
        self,
        job_id: str,
        state: RouteState,
        limit: int,
        *,
        exclude_groups: frozenset[str] = frozenset(),
        exclude_stores: frozenset[str] = frozenset(),
    ) -> tuple[RouteRecord, ...]: ...
    def pending_route_groups(self, job_id: str) -> frozenset[str]: ...
    def route_group_states(
        self, job_id: str, *, exclude_pending_of: frozenset[str] = frozenset()
    ) -> frozenset[tuple[str, RouteState]]: ...
    def queue_routes(
        self, routes: tuple[RouteRecord, ...], outbox: tuple[OutboxEntry, ...], now: datetime
    ) -> None: ...
    def requeue_failed_routes(self, job_id: str, now: datetime) -> int: ...
    def enqueue_outbox(self, outbox: tuple[OutboxEntry, ...], now: datetime) -> None: ...
    def reset_checkpoints(self, job_id: str, route_keys: tuple[str, ...]) -> int: ...
    def route_for_update(
        self, organization_id: str, route_key: str, *, lock: bool = True
    ) -> RouteRecord | None: ...
    def record_route(
        self,
        route_key: str,
        state: RouteState,
        now: datetime,
        *,
        item_count: int | None = None,
        item_root: str | None = None,
        safe_error_code: str | None = None,
        expected_attempt: int | None = None,
        unless_states: frozenset[RouteState] = frozenset(),
    ) -> bool: ...
    def routes_of_job(self, job_id: str) -> tuple[RouteRecord, ...]: ...
    def add_materialized_lineage(
        self, job: CoordinatedJob, route: RouteRecord, item_count: int, now: datetime
    ) -> None: ...
    def update_entry_states(
        self, job: CoordinatedJob, states: Mapping[EntryKey, EntryState]
    ) -> None: ...
    def omission_counts(self, job: CoordinatedJob) -> dict[str, int]: ...
    def save_receipt(self, job_id: str, receipt: MaterializationReceipt) -> None: ...

    # -- recovery and outbox ---------------------------------------------------------
    def stale_dispatched_routes(
        self, cutoff: datetime, limit: int, *, exclude_stores: frozenset[str] = ...
    ) -> tuple[tuple[str, str], ...]: ...
    def stores_with_results_since(self, since: datetime) -> frozenset[str]: ...
    def mark_route_timeout(self, route_key: str, cutoff: datetime, now: datetime) -> bool: ...
    def waiting_job_ids(self, limit: int) -> tuple[str, ...]: ...
    def dispatched_counts_by_store(self) -> dict[str, int]: ...
    def routes_by_keys(self, keys: set[tuple[str, str]]) -> dict[tuple[str, str], RouteRecord]: ...
    def record_routes(
        self,
        outcomes: Sequence[tuple[str, RouteState, int | None, str | None, str | None, int]],
        now: datetime,
        *,
        unless_states: frozenset[RouteState] = ...,
    ) -> set[str]: ...
    def add_materialized_lineage_many(
        self, job: CoordinatedJob, items: Sequence[tuple[RouteRecord, int]], now: datetime
    ) -> None: ...
    def pending_outbox(
        self, now: datetime, limit: int, *, store_module: str | None = ...
    ) -> tuple[OutboxEntry, ...]: ...
    def mark_outbox_published(self, entry: OutboxEntry, now: datetime) -> None: ...
    def mark_outbox_published_many(self, entries: Sequence[OutboxEntry], now: datetime) -> None: ...
    def defer_outbox(self, event_id: str, until: datetime) -> None: ...

    # -- manifest lifecycle, reconciliation feed and resync --------------------------
    def set_lifecycle(
        self, organization_id: str, manifest_id: str, version: int, lifecycle: str
    ) -> None: ...
    def manifest_lifecycle(
        self, organization_id: str, manifest_id: str, version: int
    ) -> str | None: ...
    def job_id_for_manifest(
        self, organization_id: str, manifest_id: str, version: int
    ) -> str | None: ...
    def published_manifests(
        self, organization_id: str, limit: int
    ) -> tuple[tuple[str, int], ...]: ...
    def cancel_job_outbox(self, job_id: str, now: datetime) -> int: ...
    def feed_cursor(self, organization_id: str, kind: str) -> str | None: ...
    def save_feed_cursor(
        self, organization_id: str, kind: str, cursor: str | None, now: datetime
    ) -> None: ...
    def claim_resyncs(self, now: datetime, limit: int) -> tuple[ResyncRequest, ...]: ...
    def finish_resync(
        self, resync_id: str, state: str, now: datetime, safe_error_code: str | None = None
    ) -> None: ...
    def latest_job(
        self, organization_id: str, *, manifest_id: str | None, scope_key: str | None
    ) -> str | None: ...
    def rearm_job(self, job_id: str, now: datetime) -> int: ...
    def redispatch_failed_routes(self, job_id: str, now: datetime) -> int: ...

    # -- current heads and store visibility -----------------------------------------
    def get_head(self, organization_id: str, scope_key: str) -> MaterializedHead | None: ...
    def compare_and_set_head(
        self, expected: MaterializedHead | None, updated: MaterializedHead
    ) -> bool: ...
    def head_candidates(self, limit: int) -> tuple[HeadCandidate, ...]: ...
    def verified_stores(self, receipt_id: str) -> tuple[str, ...]: ...
    def revoked_heads(self, limit: int) -> tuple[MaterializedHead, ...]: ...
    def current_heads(self, limit: int) -> tuple[MaterializedHead, ...]: ...
    def mark_head_revoked(self, head: MaterializedHead, now: datetime) -> None: ...


UnitOfWorkFactory = Callable[[], AbstractContextManager[CoordinationRepository]]

__all__ = [
    "ClaimedWork",
    "CoordinationRepository",
    "OutboxEntry",
    "ResyncRequest",
    "UnitOfWorkFactory",
]
