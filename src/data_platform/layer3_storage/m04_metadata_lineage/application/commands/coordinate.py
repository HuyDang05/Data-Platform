"""L3-M04 coordination: plan → issue reference receipt → dispatch → gather → complete.

Every step is one short transaction obtained from the unit-of-work factory, guarded by the job
lease fence. A crashed worker leaves the job claimable once its lease expires, and every step is
replay-safe, so a manifest of tens of thousands of entries is processed in resumable batches.
"""

import logging
import time
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from ...domain.errors import IntegrityError, StaleFenceError
from ...domain.jobs import JobState
from ...domain.manifests import canonical_hash
from ...domain.receipts import ReceiptCandidate, StoreResult, finalize_receipt
from ...domain.reference_receipts import ReferenceReceipt
from ...domain.routing import (
    EMPTY_ROOT,
    PENDING_ROUTE_STATES,
    STORE_MODULES,
    CoordinatedJob,
    EntryKey,
    EntryRecord,
    JobOutcome,
    JobPhase,
    RouteRecord,
    RouteState,
    StreamingRoot,
    entry_state_for,
    evaluate_routes,
    held_groups,
    plan_entries,
    retry_delay,
)
from ...ports.coordination import CoordinationRepository, OutboxEntry, UnitOfWorkFactory
from ...public.v1.route import (
    MaterializationRouteV1,
    RouteReferenceReceiptV1,
    RouteResultAckV1,
    RouteResultV1,
)

ROUTE_DISPATCH_EVENT = "layer3.m04.route-dispatch.v1"
#: Many single-page routes of one job in one message (each route keeps its own row/result).
ROUTE_BUNDLE_EVENT = "layer3.m04.route-bundle.v1"
ROUTE_BUNDLE_CONTRACT = "data-platform.l3.m04.route-bundle.v1"
#: (store, group) pairs whose routes are one small single-page artifact each.
BUNDLED_GROUPS = frozenset({("L3-M01", "SEMANTIC_ARTIFACTS")})
Clock = Callable[[], datetime]
LOGGER = logging.getLogger(__name__)
#: Entries of a planning batch that no store materializes (see ``plan_entries``).
UnroutedEntries = Callable[[CoordinatedJob, tuple[EntryRecord, ...]], frozenset[EntryKey]]


@dataclass(frozen=True, slots=True)
class CoordinationSettings:
    plan_batch: int = 500
    dispatch_batch: int = 500
    lease_seconds: float = 60.0
    deadline_seconds: float = 20.0
    max_attempts: int = 5
    route_timeout: timedelta = timedelta(minutes=30)
    outbox_batch: int = 200
    outbox_retry: timedelta = timedelta(seconds=60)
    reconcile_batch: int = 200
    #: Backpressure: at most this many routes sit on the broker (DISPATCHED) at once. A
    #: route's timeout clock starts when it is published, so relaying faster than the
    #: stores drain would make queued-but-healthy routes time out and be re-run.
    #: Applied per store, so a saturated store never starves another one's routes.
    max_in_flight: int = 1200
    #: A store that recorded a result this recently is draining its queue, not losing
    #: messages: its DISPATCHED routes are not timed out (only a silent store's are).
    progress_window: timedelta = timedelta(minutes=10)
    #: Routes per bundle message (1 disables bundling).
    bundle_size: int = 100
    #: Stores deliberately not run here (``enable_layer3_*_runtime`` off). Never a store
    #: that is merely down: those routes must wait, not be dropped.
    disabled_stores: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not (
            1 <= self.plan_batch <= 5000
            and 1 <= self.dispatch_batch <= 5000
            and 0 < self.deadline_seconds < self.lease_seconds <= 600
            and 1 <= self.max_attempts <= 20
            and self.route_timeout > timedelta(0)
            and 1 <= self.outbox_batch <= 1000
            and self.max_in_flight >= 1
            and self.progress_window > timedelta(0)
            and 1 <= self.bundle_size <= 500
        ):
            raise ValueError("INVALID_COORDINATION_SETTINGS")


@dataclass(frozen=True, slots=True)
class CoordinationSummary:
    status: str
    job_id: str | None = None
    phase: str | None = None
    steps: int = 0
    more_work: bool = False
    queued_routes: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "job_id": self.job_id,
            "phase": self.phase,
            "steps": self.steps,
            "more_work": self.more_work,
            "queued_routes": self.queued_routes,
        }


def _utc_now() -> datetime:
    return datetime.now(UTC)


def evaluate_job(
    repository: CoordinationRepository,
    job_id: str,
    now: datetime,
    max_attempts: int,
    disabled_stores: frozenset[str] = frozenset(),
) -> JobPhase:
    """Close a WAITING job once every route is terminal. Caller holds the job row lock.

    Routes planned before a store was disabled never run; while still pending they are
    left out, exactly as if they had not been planned (see ``plan_entries``).
    """
    job = repository.job_snapshot(job_id, for_update=True)
    if job.state != JobState.RUNNING or job.phase != JobPhase.WAITING:
        return job.phase
    # Cheap summary first: this runs after every route result, and loading every route of a
    # 20k-route job each time made result recording quadratic (seconds per result).
    summary = repository.route_group_states(job_id, exclude_pending_of=disabled_stores)
    pending = {group for group, state in summary if state in PENDING_ROUTE_STATES}
    held = held_groups(pending)
    if any(state == RouteState.PLANNED and group not in held for group, state in summary):
        # A prerequisite group finished: dispatch the routes that were held behind it.
        repository.set_phase(job_id, JobPhase.DISPATCHING, now)
        return JobPhase.DISPATCHING
    if pending:
        return JobPhase.WAITING
    routes = tuple(
        route
        for route in repository.routes_of_job(job_id)
        if not (route.store_module in disabled_stores and route.state in PENDING_ROUTE_STATES)
    )
    outcome = evaluate_routes((route.state for route in routes), job.attempt, max_attempts)
    if outcome == JobOutcome.WAITING:
        return JobPhase.WAITING
    by_entry: dict[EntryKey, list[RouteState]] = defaultdict(list)
    for route in routes:
        by_entry[route.entry_key].append(route.state)
    repository.update_entry_states(
        job, {key: entry_state_for(states) for key, states in by_entry.items()}
    )
    if outcome == JobOutcome.COMPLETED:
        reference = repository.get_reference_receipt(job_id)
        if reference is None:
            raise IntegrityError("REFERENCE_RECEIPT_MISSING")
        receipt = finalize_receipt(
            _receipt_candidate(job, routes, by_entry, reference, repository.omission_counts(job))
        )
        repository.save_receipt(job_id, receipt)
        repository.finish_job(job_id, JobState.COMPLETED, JobPhase.DONE, now)
        return JobPhase.DONE
    if outcome == JobOutcome.FAILED_INTEGRITY:
        repository.finish_job(
            job_id,
            JobState.FAILED_INTEGRITY,
            JobPhase.DONE,
            now,
            safe_error_code="ROUTE_FAILED_INTEGRITY",
        )
        return JobPhase.DONE
    if outcome == JobOutcome.EXHAUSTED:
        repository.finish_job(
            job_id,
            JobState.PARTIAL_FAILED,
            JobPhase.DONE,
            now,
            safe_error_code="RETRY_BUDGET_EXHAUSTED",
        )
        return JobPhase.DONE
    repository.finish_job(
        job_id,
        JobState.FAILED_RETRYABLE,
        JobPhase.WAITING,
        now,
        next_retry_at=now + retry_delay(job.attempt),
        safe_error_code="ROUTE_FAILED_RETRYABLE",
    )
    return JobPhase.WAITING


def _receipt_candidate(
    job: CoordinatedJob,
    routes: tuple[RouteRecord, ...],
    by_entry: Mapping[EntryKey, list[RouteState]],
    reference: ReferenceReceipt,
    omissions: dict[str, int],
) -> ReceiptCandidate:
    stores: list[StoreResult] = []
    for module in STORE_MODULES:
        owned = sorted(
            (route for route in routes if route.store_module == module),
            key=lambda route: route.route_key,
        )
        if not owned:
            stores.append(StoreResult(module, "NOT_APPLICABLE", 0, EMPTY_ROOT))
            continue
        root = StreamingRoot("L3-M04-STORE-ROOT-V1").extend(
            f"{route.route_key}:{route.item_root}" for route in owned
        )
        stores.append(
            StoreResult(
                module,
                "VERIFIED"
                if all(route.state == RouteState.VERIFIED for route in owned)
                else "FAILED",
                sum(route.item_count or 0 for route in owned),
                root.hexdigest(),
            )
        )
    verified = sum(1 for states in by_entry.values() if set(states) == {RouteState.VERIFIED})
    failed = sum(
        1
        for states in by_entry.values()
        if {RouteState.FAILED_INTEGRITY, RouteState.FAILED_RETRYABLE} & set(states)
    )
    lineage_root = canonical_hash(
        "L3-M04-MATERIALIZED-LINEAGE-V1",
        (
            reference.declared_lineage_root,
            [stores_item.item_root for stores_item in stores],
        ),
    )
    return ReceiptCandidate(
        job.completeness,
        len(by_entry),
        verified,
        failed,
        omissions,
        tuple(stores),
        reference.reference_root,
        reference.evidence_root,
        lineage_root,
        reference.required_links_complete,
    )


class CoordinateMaterialization:
    """Advance one claimed job through bounded, fenced, replay-safe batches."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        settings: CoordinationSettings | None = None,
        *,
        clock: Clock = _utc_now,
        monotonic: Callable[[], float] = time.monotonic,
        unrouted_entries: UnroutedEntries | None = None,
    ) -> None:
        self._uow = unit_of_work
        self._settings = settings or CoordinationSettings()
        self._clock = clock
        self._monotonic = monotonic
        self._unrouted = unrouted_entries

    def _unrouted_keys(
        self, job: CoordinatedJob, entries: tuple[EntryRecord, ...]
    ) -> frozenset[EntryKey]:
        if self._unrouted is None:
            return frozenset()
        try:
            return self._unrouted(job, entries)
        except Exception:  # never block planning: the store path still skips them
            LOGGER.warning("l3_m04_unrouted_entry_lookup_failed job=%s", job.job_id)
            return frozenset()

    def execute(self, owner: str) -> CoordinationSummary:
        settings = self._settings
        lease_duration = timedelta(seconds=settings.lease_seconds)
        started = self._monotonic()
        with self._uow() as repository:
            claimed = repository.claim_work(owner, self._clock(), lease_duration)
            if claimed is None:
                return CoordinationSummary("IDLE")
            if claimed.previous_state == JobState.FAILED_RETRYABLE:
                repository.requeue_failed_routes(claimed.job_id, self._clock())
        lease = claimed.lease
        phase = JobPhase.PLANNING
        steps = queued = 0
        try:
            while True:
                if self._monotonic() - started > settings.deadline_seconds:
                    break
                with self._uow() as repository:
                    now = self._clock()
                    lease = repository.hold_lease(claimed.job_id, lease, now, lease_duration)
                    phase, count = self._step(repository, claimed.job_id, now)
                steps += 1
                queued += count
                if phase in {JobPhase.WAITING, JobPhase.DONE}:
                    break
        except StaleFenceError:
            return CoordinationSummary("LEASE_LOST", claimed.job_id, phase.value, steps)
        with self._uow() as repository:
            repository.release_lease(claimed.job_id, lease, self._clock())
        more = phase not in {JobPhase.WAITING, JobPhase.DONE}
        return CoordinationSummary("PROGRESSED", claimed.job_id, phase.value, steps, more, queued)

    def _step(
        self, repository: CoordinationRepository, job_id: str, now: datetime
    ) -> tuple[JobPhase, int]:
        job = repository.job_snapshot(job_id)
        if job.phase == JobPhase.PLANNING:
            return self._plan(repository, job, now), 0
        if job.phase == JobPhase.ISSUING:
            return self._issue(repository, job, now), 0
        if job.phase == JobPhase.DISPATCHING:
            return self._dispatch(repository, job, now)
        if job.phase == JobPhase.WAITING:
            return evaluate_job(
                repository, job_id, now, self._settings.max_attempts, self._settings.disabled_stores
            ), 0
        return job.phase, 0

    def _plan(
        self, repository: CoordinationRepository, job: CoordinatedJob, now: datetime
    ) -> JobPhase:
        if job.planned_entry_count == 0 and job.lifecycle in {"SUPERSEDED", "REVOKED"}:
            repository.finish_job(
                job.job_id,
                JobState.REVOKED if job.lifecycle == "REVOKED" else JobState.SUPERSEDED_BEFORE_SYNC,
                JobPhase.DONE,
                now,
                safe_error_code=f"MANIFEST_{job.lifecycle}",
            )
            return JobPhase.DONE
        entries = repository.entry_page(job, job.planned_entry_count, self._settings.plan_batch)
        if not entries:
            repository.set_phase(job.job_id, JobPhase.ISSUING, now, planned=True)
            return JobPhase.ISSUING
        unrouted = self._unrouted_keys(job, entries)
        repository.save_plan(
            job, plan_entries(job, entries, self._settings.disabled_stores, unrouted), now
        )
        return JobPhase.PLANNING

    def _issue(
        self, repository: CoordinationRepository, job: CoordinatedJob, now: datetime
    ) -> JobPhase:
        references = StreamingRoot("L3-M04-REFERENCE-SET-V1").extend(
            repository.iter_reference_ids(job.job_id)
        )
        evidence = StreamingRoot("L3-M04-EVIDENCE-SET-V1").extend(
            repository.iter_reference_ids(job.job_id, "EVIDENCE")
        )
        receipt = ReferenceReceipt.issue(
            job_id=job.job_id,
            organization_id=job.organization_id,
            manifest_id=job.manifest_id,
            manifest_version=job.manifest_version,
            manifest_checksum=job.manifest_checksum,
            reference_root=references.hexdigest(),
            reference_count=references.count,
            evidence_root=evidence.hexdigest(),
            manifest_lineage_root=job.manifest_lineage_root,
            entry_root=job.entry_root,
            # Only GOVERNED_BY_MANIFEST is required at planning time and it is always declared.
            required_links_complete=True,
        )
        repository.save_reference_receipt(receipt, now)
        repository.set_phase(job.job_id, JobPhase.DISPATCHING, now)
        return JobPhase.DISPATCHING

    def _dispatch(
        self, repository: CoordinationRepository, job: CoordinatedJob, now: datetime
    ) -> tuple[JobPhase, int]:
        reference = repository.get_reference_receipt(job.job_id)
        if reference is None:
            repository.set_phase(job.job_id, JobPhase.ISSUING, now)
            return JobPhase.ISSUING, 0
        routes = repository.routes_in_state(
            job.job_id,
            RouteState.PLANNED,
            self._settings.dispatch_batch,
            exclude_groups=held_groups(repository.pending_route_groups(job.job_id)),
            exclude_stores=self._settings.disabled_stores,
        )
        if not routes:
            repository.set_phase(job.job_id, JobPhase.WAITING, now)
            return evaluate_job(
                repository,
                job.job_id,
                now,
                self._settings.max_attempts,
                self._settings.disabled_stores,
            ), 0
        singles = [r for r in routes if (r.store_module, r.group_kind) not in BUNDLED_GROUPS]
        bundled = [r for r in routes if (r.store_module, r.group_kind) in BUNDLED_GROUPS]
        size = self._settings.bundle_size
        if size == 1:
            singles, bundled = list(routes), []
        outbox = tuple(_route_message(job, route, reference) for route in singles) + tuple(
            _bundle_message(job, tuple(bundled[start : start + size]), reference)
            for start in range(0, len(bundled), size)
        )
        repository.queue_routes(routes, outbox, now)
        return JobPhase.DISPATCHING, len(routes)


def _bundle_message(
    job: CoordinatedJob, routes: tuple[RouteRecord, ...], reference: ReferenceReceipt
) -> OutboxEntry:
    """One outbox row for many routes of one store; its aggregate is the first route."""
    messages = [_route_message(job, route, reference).payload for route in routes]
    return OutboxEntry(
        canonical_hash(
            "L3-M04-ROUTE-BUNDLE-V1", [(route.route_key, route.attempt) for route in routes]
        ),
        job.organization_id,
        ROUTE_BUNDLE_EVENT,
        routes[0].route_key,
        {
            "contract": ROUTE_BUNDLE_CONTRACT,
            "target_module": routes[0].store_module,
            "organization_id": job.organization_id,
            "job_id": job.job_id,
            "routes": messages,
        },
    )


def _route_message(
    job: CoordinatedJob, route: RouteRecord, reference: ReferenceReceipt
) -> OutboxEntry:
    message = MaterializationRouteV1(
        organization_id=job.organization_id,
        correlation_id=job.job_id,
        job_id=job.job_id,
        route_id=route.route_key,
        attempt=route.attempt,
        target_module=route.store_module,  # type: ignore[arg-type]
        group_kind=route.group_kind,  # type: ignore[arg-type]
        producer_module=route.producer_module,  # type: ignore[arg-type]
        scope_key=job.scope_key,
        manifest_id=job.manifest_id,
        manifest_version=job.manifest_version,
        manifest_checksum=job.manifest_checksum,
        artifact_id=route.artifact_id,
        artifact_version=route.artifact_version,
        artifact_checksum=route.artifact_checksum,
        source_reference_ids=route.source_reference_ids[:32],
        reference_validation_receipt=RouteReferenceReceiptV1(
            receipt_id=reference.receipt_id,
            receipt_checksum=reference.receipt_checksum,
            reference_set_root=reference.reference_root,
        ),
    )
    return OutboxEntry(
        canonical_hash("L3-M04-ROUTE-DISPATCH-V1", (route.route_key, route.attempt)),
        job.organization_id,
        ROUTE_DISPATCH_EVENT,
        route.route_key,
        message.model_dump(mode="json"),
    )


class RecordRouteResult:
    """Apply one store outcome under the job row lock, then try to close the job."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        settings: CoordinationSettings | None = None,
        *,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        self._settings = settings or CoordinationSettings()
        self._clock = clock

    def execute(self, result: RouteResultV1) -> RouteResultAckV1:
        """Record one store outcome without holding the job lock on the hot path.

        Each result is an atomic compare-and-set on its route row (same attempt, not yet
        terminal), so REPAIR (which bumps the attempt) and reconcile timeouts stay correct while
        results of one job are recorded in parallel. It commits before the job is looked at, so
        no transaction holds a route row while waiting for the job row (the coordinator locks
        job → routes). Only a result that may close the job takes the job lock.
        """
        now = self._clock()
        with self._uow() as repository:
            route = repository.route_for_update(result.organization_id, result.route_id, lock=False)
            if route is None:
                raise LookupError("L3_M04_ROUTE_NOT_FOUND")
            if route.store_module != result.store_module:
                raise IntegrityError("ROUTE_STORE_MISMATCH")
            job = repository.job_snapshot(route.job_id)
            if result.attempt != route.attempt:
                return self._ack(result, "STALE", job.phase)
            if route.state == RouteState.VERIFIED:
                if result.state == "VERIFIED" and (route.item_count, route.item_root) == (
                    result.item_count,
                    result.item_root,
                ):
                    return self._ack(result, "UNCHANGED", job.phase)
                raise IntegrityError("ROUTE_RESULT_CONFLICT")
            if route.state == RouteState.FAILED_INTEGRITY:
                return self._ack(result, "IGNORED", job.phase)
            terminal = frozenset({RouteState.VERIFIED, RouteState.FAILED_INTEGRITY})
            if result.state == "VERIFIED":
                recorded = repository.record_route(
                    route.route_key,
                    RouteState.VERIFIED,
                    now,
                    item_count=result.item_count,
                    item_root=result.item_root,
                    expected_attempt=result.attempt,
                    unless_states=terminal,
                )
                if recorded:
                    repository.add_materialized_lineage(job, route, result.item_count, now)
            else:
                recorded = repository.record_route(
                    route.route_key,
                    RouteState(result.state),
                    now,
                    safe_error_code=result.safe_error_code,
                    expected_attempt=result.attempt,
                    unless_states=terminal,
                )
            if not recorded:  # a concurrent REPAIR/reconcile/duplicate won the row
                return self._ack(result, "STALE", job.phase)
        with self._uow() as repository:
            disabled = self._settings.disabled_stores
            summary = repository.route_group_states(route.job_id, exclude_pending_of=disabled)
            pending = {group for group, state in summary if state in PENDING_ROUTE_STATES}
            held = held_groups(pending)
            releasable = any(
                state == RouteState.PLANNED and group not in held for group, state in summary
            )
            if pending and not releasable:
                return self._ack(result, "ACCEPTED", JobPhase.WAITING)
            phase = evaluate_job(
                repository, route.job_id, now, self._settings.max_attempts, disabled
            )
            return self._ack(result, "ACCEPTED", phase)

    @staticmethod
    def _ack(result: RouteResultV1, status: str, phase: JobPhase) -> RouteResultAckV1:
        return RouteResultAckV1(
            organization_id=result.organization_id,
            route_id=result.route_id,
            status=status,  # type: ignore[arg-type]
            job_phase=phase.value,
        )


class ReconcileJobs:
    """Time out silent DISPATCHED routes and close WAITING jobs whose last result was lost."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        settings: CoordinationSettings | None = None,
        *,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        self._settings = settings or CoordinationSettings()
        self._clock = clock

    def execute(self, _command: Mapping[str, object] | None = None) -> dict[str, int]:
        now = self._clock()
        cutoff = now - self._settings.route_timeout
        with self._uow() as repository:
            draining = repository.stores_with_results_since(now - self._settings.progress_window)
            stale = repository.stale_dispatched_routes(
                cutoff, self._settings.reconcile_batch, exclude_stores=draining
            )
        by_job: dict[str, list[str]] = defaultdict(list)
        for job_id, key in stale:
            by_job[job_id].append(key)
        timed_out = 0
        for job_id, keys in by_job.items():
            with self._uow() as repository:
                repository.job_snapshot(job_id, for_update=True)
                timed_out += sum(repository.mark_route_timeout(key, cutoff, now) for key in keys)
                evaluate_job(
                    repository,
                    job_id,
                    now,
                    self._settings.max_attempts,
                    self._settings.disabled_stores,
                )
        with self._uow() as repository:
            waiting = repository.waiting_job_ids(self._settings.reconcile_batch)
        closed = 0
        for job_id in waiting:
            with self._uow() as repository:
                if (
                    evaluate_job(
                        repository,
                        job_id,
                        now,
                        self._settings.max_attempts,
                        self._settings.disabled_stores,
                    )
                    != JobPhase.WAITING
                ):
                    closed += 1
        return {"timed_out_routes": timed_out, "closed_jobs": closed}


RoutePublisher = Callable[[str, Mapping[str, Any]], None]


class RecordRouteResults:
    """``RecordRouteResult`` for a whole bundle: one CAS update batch, one job evaluation."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        settings: CoordinationSettings | None = None,
        *,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        self._settings = settings or CoordinationSettings()
        self._clock = clock

    def execute(self, results: Sequence[RouteResultV1]) -> dict[str, object]:
        now = self._clock()
        counts: dict[str, int] = defaultdict(int)
        jobs: set[str] = set()
        terminal = frozenset({RouteState.VERIFIED, RouteState.FAILED_INTEGRITY})
        with self._uow() as repository:
            routes = repository.routes_by_keys({(r.organization_id, r.route_id) for r in results})
            accepted: list[tuple[RouteResultV1, RouteRecord]] = []
            for result in results:
                route = routes.get((result.organization_id, result.route_id))
                if route is None or route.store_module != result.store_module:
                    counts["REJECTED"] += 1
                elif result.attempt != route.attempt:
                    counts["STALE"] += 1
                elif route.state == RouteState.VERIFIED:
                    same = result.state == "VERIFIED" and (route.item_count, route.item_root) == (
                        result.item_count,
                        result.item_root,
                    )
                    counts["UNCHANGED" if same else "CONFLICT"] += 1
                elif route.state == RouteState.FAILED_INTEGRITY:
                    counts["IGNORED"] += 1
                else:
                    accepted.append((result, route))
            recorded = repository.record_routes(
                [
                    (
                        route.route_key,
                        RouteState(result.state),
                        result.item_count if result.state == "VERIFIED" else None,
                        result.item_root if result.state == "VERIFIED" else None,
                        None if result.state == "VERIFIED" else result.safe_error_code,
                        result.attempt,
                    )
                    for result, route in accepted
                ],
                now,
                unless_states=terminal,
            )
            lineage: dict[str, list[tuple[RouteRecord, int]]] = defaultdict(list)
            for result, route in accepted:
                if route.route_key not in recorded:
                    counts["STALE"] += 1  # a concurrent REPAIR/reconcile/duplicate won the row
                    continue
                counts["ACCEPTED"] += 1
                jobs.add(route.job_id)
                if result.state == "VERIFIED":
                    lineage[route.job_id].append((route, result.item_count or 0))
            for job_id, items in lineage.items():
                repository.add_materialized_lineage_many(
                    repository.job_snapshot(job_id), items, now
                )
        phases: dict[str, str] = {}
        disabled = self._settings.disabled_stores
        for job_id in sorted(jobs):
            with self._uow() as repository:
                summary = repository.route_group_states(job_id, exclude_pending_of=disabled)
                pending = {group for group, state in summary if state in PENDING_ROUTE_STATES}
                held = held_groups(pending)
                releasable = any(
                    state == RouteState.PLANNED and group not in held for group, state in summary
                )
                if pending and not releasable:
                    phases[job_id] = JobPhase.WAITING.value
                    continue
                phases[job_id] = evaluate_job(
                    repository, job_id, now, self._settings.max_attempts, disabled
                ).value
        if counts.get("CONFLICT"):
            LOGGER.warning("l3_m04_bundle_result_conflicts count=%s", counts["CONFLICT"])
        return {"counts": dict(counts), "phases": phases}


class PublishOutbox:
    """Relay committed dispatch messages; publishing marks the route DISPATCHED."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        publisher: RoutePublisher | None,
        settings: CoordinationSettings | None = None,
        *,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        self._publisher = publisher
        self._settings = settings or CoordinationSettings()
        self._clock = clock

    @property
    def configured(self) -> bool:
        return self._publisher is not None

    def execute(self) -> dict[str, object]:
        if self._publisher is None:
            return {"status": "NO_PUBLISHER", "published": 0, "deferred": 0, "more_work": False}
        now = self._clock()
        deferred = 0
        sent: list[OutboxEntry] = []
        more_work = False
        with self._uow() as repository:
            in_flight = repository.dispatched_counts_by_store()
            entries: list[OutboxEntry] = []
            for store in STORE_MODULES:
                if store in self._settings.disabled_stores:
                    continue
                # Each store drains its own queue: a backlog in one never blocks another.
                budget = min(
                    self._settings.outbox_batch,
                    self._settings.max_in_flight - in_flight.get(store, 0),
                )
                if budget <= 0:
                    continue
                batch = repository.pending_outbox(now, budget, store_module=store)
                more_work |= len(batch) >= budget == self._settings.outbox_batch
                entries.extend(batch)
            if not entries:
                return {
                    "status": "THROTTLED" if in_flight else "IDLE",
                    "published": 0,
                    "deferred": 0,
                    "in_flight": in_flight,
                    "more_work": False,
                }
            for entry in entries:
                try:
                    self._publisher(entry.event_type, entry.payload)
                except Exception:
                    repository.defer_outbox(entry.event_id, now + self._settings.outbox_retry)
                    deferred += 1
                    continue
                sent.append(entry)
            # Same transaction as before, two statements instead of two per message.
            repository.mark_outbox_published_many(sent, now)
        published = len(sent)
        return {
            "status": "PUBLISHED",
            "published": published,
            "deferred": deferred,
            "in_flight": in_flight,
            "more_work": more_work,
        }


__all__ = [
    "ROUTE_BUNDLE_EVENT",
    "ROUTE_DISPATCH_EVENT",
    "CoordinateMaterialization",
    "CoordinationSettings",
    "CoordinationSummary",
    "PublishOutbox",
    "ReconcileJobs",
    "RecordRouteResult",
    "RecordRouteResults",
    "RoutePublisher",
    "evaluate_job",
]
