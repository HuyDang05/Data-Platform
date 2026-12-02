"""Reconcile L3-M04 with the owner's published manifests, apply lifecycle and run resyncs.

* ``SyncPublishedManifests`` pulls the L2-M08 published-manifest cursor (reconciliation, not event
  delivery): an unknown PUBLISHED manifest is registered; a known manifest whose owner lifecycle
  moved to SUPERSEDED/REVOKED gets that lifecycle applied. The cursor position is durable per
  organization; a periodic ``full`` sweep restarts it so nothing committed out of order is missed.
* ``ApplyManifestLifecycle`` records the lifecycle and stops work that must not continue: a
  revoked manifest's job is finished ``REVOKED`` and its undispatched routes are cancelled; a
  superseded manifest whose job never started is finished ``SUPERSEDED_BEFORE_SYNC``.
* ``ProcessResyncRequests`` executes accepted operator resyncs (VERIFY_ONLY, REPAIR).
  REPAIR re-arms a failed job, re-dispatches failed routes of a running one and, for a
  COMPLETED job, re-sends every verified route so a store that lost data after completion (for
  example a graph restored from an empty volume) is rebuilt; ``PublishHeads`` then re-activates
  that store's visibility for the unchanged current head.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from ...domain.jobs import JobState
from ...domain.manifests import canonical_hash
from ...domain.routing import JobPhase, RouteState
from ...ports.coordination import UnitOfWorkFactory
from ...ports.manifest_reader import ManifestFeed, ManifestReader
from ...public.v1.intake import ManifestIntakeRequestV1
from ...public.v1.lifecycle import ManifestLifecycleCommandV1, ManifestLifecycleResultV1

FEED_CURSOR_KIND = "L2-M08-PUBLISHED-MANIFESTS"
_ACTIVE = frozenset({JobState.PENDING, JobState.RUNNING, JobState.FAILED_RETRYABLE})
_REPAIRABLE = frozenset(
    {JobState.FAILED_RETRYABLE, JobState.PARTIAL_FAILED, JobState.FAILED_INTEGRITY}
)
Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ApplyManifestLifecycle:
    def __init__(self, unit_of_work: UnitOfWorkFactory, *, clock: Clock = _utc_now) -> None:
        self._uow = unit_of_work
        self._clock = clock

    def execute(self, command: ManifestLifecycleCommandV1) -> ManifestLifecycleResultV1:
        now = self._clock()
        org, manifest_id, version = (
            command.organization_id,
            command.manifest_id,
            command.manifest_version,
        )
        with self._uow() as repository:
            current = repository.manifest_lifecycle(org, manifest_id, version)
            if current is None:
                return self._result(command, "UNKNOWN_MANIFEST")
            job_id = repository.job_id_for_manifest(org, manifest_id, version)
            job = None if job_id is None else repository.job_snapshot(job_id, for_update=True)
            if current == command.lifecycle and (job is None or job.state not in _ACTIVE):
                return self._result(command, "UNCHANGED", None if job is None else job.state.value)
            if current != "REVOKED":  # REVOKED is final; never downgrade it to SUPERSEDED
                repository.set_lifecycle(org, manifest_id, version, command.lifecycle)
            cancelled = 0
            state = None if job is None else job.state
            if job is not None and command.lifecycle == "REVOKED" and job.state in _ACTIVE:
                repository.finish_job(
                    job.job_id,
                    JobState.REVOKED,
                    JobPhase.DONE,
                    now,
                    safe_error_code="MANIFEST_REVOKED",
                )
                cancelled = repository.cancel_job_outbox(job.job_id, now)
                state = JobState.REVOKED
            elif (
                job is not None
                and command.lifecycle == "SUPERSEDED"
                and job.state == JobState.PENDING
            ):
                repository.finish_job(
                    job.job_id,
                    JobState.SUPERSEDED_BEFORE_SYNC,
                    JobPhase.DONE,
                    now,
                    safe_error_code="MANIFEST_SUPERSEDED",
                )
                state = JobState.SUPERSEDED_BEFORE_SYNC
            # A RUNNING superseded job finishes: its results stay pinned to its own version
            # and the visibility head decides what is current.
        return self._result(command, "APPLIED", None if state is None else state.value, cancelled)

    @staticmethod
    def _result(
        command: ManifestLifecycleCommandV1,
        status: str,
        job_state: str | None = None,
        cancelled: int = 0,
    ) -> ManifestLifecycleResultV1:
        return ManifestLifecycleResultV1(
            organization_id=command.organization_id,
            manifest_id=command.manifest_id,
            manifest_version=command.manifest_version,
            status=status,  # type: ignore[arg-type]
            job_state=job_state,
            cancelled_dispatches=cancelled,
        )


@dataclass(slots=True)
class SyncSummary:
    organizations: int = 0
    scanned: int = 0
    registered: int = 0
    unchanged: int = 0
    skipped: int = 0
    conflicts: int = 0
    lifecycle_applied: int = 0
    more_work: bool = False
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "organizations": self.organizations,
            "scanned": self.scanned,
            "registered": self.registered,
            "unchanged": self.unchanged,
            "skipped": self.skipped,
            "conflicts": self.conflicts,
            "lifecycle_applied": self.lifecycle_applied,
            "more_work": self.more_work,
            "errors": list(self.errors),
        }


class SyncPublishedManifests:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        feed: ManifestFeed,
        register: Any,
        lifecycle: ApplyManifestLifecycle,
        *,
        page_size: int = 20,
        deadline_seconds: float = 20.0,
        clock: Clock = _utc_now,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 1 <= page_size <= 500 or not 0 < deadline_seconds <= 120:
            raise ValueError("invalid manifest sync budget")
        self._uow = unit_of_work
        self._feed = feed
        self._register = register  # executes ManifestIntakeRequestV1 in its own transaction
        self._lifecycle = lifecycle
        self._page_size = page_size
        self._deadline = deadline_seconds
        self._clock = clock
        self._monotonic = monotonic

    def execute(self, organization_ids: tuple[str, ...], *, full: bool = False) -> SyncSummary:
        summary = SyncSummary()
        started = self._monotonic()
        for organization_id in dict.fromkeys(organization_ids):
            summary.organizations += 1
            try:
                if not self._scan(organization_id, full, started, summary):
                    summary.more_work = True
                    break
                self._check_lifecycles(organization_id, summary)
            except Exception as error:  # one organization must not block the others
                summary.errors.append(f"{organization_id}:{type(error).__name__}"[:128])
        return summary

    def _scan(self, organization_id: str, full: bool, started: float, summary: SyncSummary) -> bool:
        """Returns False when the deadline interrupted the scan (the cursor is saved)."""
        with self._uow() as repository:
            cursor = None if full else repository.feed_cursor(organization_id, FEED_CURSOR_KIND)
        while True:
            if self._monotonic() - started > self._deadline:
                return False
            page = self._feed.list_published(organization_id, cursor, self._page_size)
            for item in page.items:
                summary.scanned += 1
                with self._uow() as repository:
                    known = repository.manifest_lifecycle(
                        organization_id, item.manifest_id, item.manifest_version
                    )
                if known is None:
                    if item.lifecycle != "PUBLISHED":
                        summary.skipped += 1  # never synced and no longer current
                        continue
                    result = self._register.execute(
                        ManifestIntakeRequestV1(
                            organization_id=organization_id,
                            correlation_id=f"sync:{item.manifest_id}:{item.manifest_version}",
                            trigger="RECONCILIATION",
                            manifest_id=item.manifest_id,
                            manifest_version=item.manifest_version,
                            manifest_checksum=item.manifest_checksum,
                            idempotency_key=(
                                f"{organization_id}:{item.manifest_id}:"
                                f"{item.manifest_version}:{item.manifest_checksum}"
                            ),
                        )
                    )
                    if result.status == "REGISTERED":
                        summary.registered += 1
                    elif result.status == "CONFLICT":
                        summary.conflicts += 1
                    else:
                        summary.unchanged += 1
                elif item.lifecycle != known and item.lifecycle != "PUBLISHED":
                    self._apply(organization_id, item.manifest_id, item.manifest_version,
                                item.lifecycle, summary)  # fmt: skip
                else:
                    summary.unchanged += 1
            if page.next_cursor is not None:
                cursor = page.next_cursor
                with self._uow() as repository:
                    repository.save_feed_cursor(
                        organization_id, FEED_CURSOR_KIND, cursor, self._clock()
                    )
            if len(page.items) < self._page_size:
                return True

    def _check_lifecycles(self, organization_id: str, summary: SyncSummary) -> None:
        """Manifests M04 still holds as PUBLISHED may have been superseded or revoked since."""
        with self._uow() as repository:
            held = repository.published_manifests(organization_id, 100)
        if not held:
            return
        versions = dict(held)
        current = self._feed.read_lifecycles(organization_id, tuple(versions))
        for manifest_id, (version, lifecycle) in current.items():
            if versions.get(manifest_id) == version and lifecycle != "PUBLISHED":
                self._apply(organization_id, manifest_id, version, lifecycle, summary)

    def _apply(
        self,
        organization_id: str,
        manifest_id: str,
        version: int,
        lifecycle: str,
        summary: SyncSummary,
    ) -> None:
        result = self._lifecycle.execute(
            ManifestLifecycleCommandV1(
                organization_id=organization_id,
                correlation_id=f"sync:{manifest_id}:{version}:{lifecycle}",
                manifest_id=manifest_id,
                manifest_version=version,
                lifecycle=lifecycle,  # type: ignore[arg-type]
            )
        )
        if result.status == "APPLIED":
            summary.lifecycle_applied += 1


class ProcessResyncRequests:
    """VERIFY_ONLY re-reads the owner manifest and checks the job; REPAIR re-arms failures."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        reader: ManifestReader,
        *,
        batch: int = 20,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        self._reader = reader
        self._batch = batch
        self._clock = clock

    def execute(self) -> dict[str, int]:
        with self._uow() as repository:
            requests = repository.claim_resyncs(self._clock(), self._batch)
        counts = {"claimed": len(requests), "completed": 0, "failed": 0, "repaired": 0}
        for request in requests:
            state, code, repaired = self._run(request)
            with self._uow() as repository:
                repository.finish_resync(request.resync_id, state, self._clock(), code)
            counts["completed" if state == "COMPLETED" else "failed"] += 1
            counts["repaired"] += repaired
        return counts

    def _run(self, request: Any) -> tuple[str, str | None, int]:
        if request.mode == "REBUILD_TEST":
            # A rebuild needs a disposable target and a full re-intake; never done in place.
            return "REBUILD_NOT_POSSIBLE", "L3-M04-REBUILD-NOT-SUPPORTED", 0
        with self._uow() as repository:
            job_id = repository.latest_job(
                request.organization_id,
                manifest_id=request.manifest_id,
                scope_key=request.scope_key,
            )
            job = None if job_id is None else repository.job_snapshot(job_id, for_update=True)
            if job is None:
                return "FAILED", "L3-M04-RESYNC-TARGET-NOT-FOUND", 0
            if request.mode == "REPAIR":
                if job.state == JobState.RUNNING:
                    # Failed routes of a job still in flight are re-dispatched in place.
                    redispatched = repository.redispatch_failed_routes(job.job_id, self._clock())
                    return "COMPLETED", None, redispatched
                if job.state == JobState.COMPLETED:
                    return (
                        "COMPLETED",
                        None,
                        _resend_verified(repository, job, request, now=self._clock()),
                    )
                if job.state not in _REPAIRABLE:
                    return "COMPLETED", None, 0  # nothing failed: repair is a no-op
                repository.rearm_job(job.job_id, self._clock())
                return "COMPLETED", None, 1
        try:
            self._reader.read_exact(
                job.organization_id, job.manifest_id, job.manifest_version, job.manifest_checksum
            )
        except (LookupError, ValueError):
            return "FAILED", "L3-M04-RESYNC-MANIFEST-MISMATCH", 0
        if job.state != JobState.COMPLETED:
            return "FAILED", f"L3-M04-RESYNC-JOB-{job.state.value}"[:128], 0
        return "COMPLETED", None, 0


#: Stores whose data lives outside the PostgreSQL catalog and can be lost independently
#: (a restored or emptied graph). Curated and vector rows share the catalog's fate, so
#: REPAIR never rewrites them.
RESENT_STORES = frozenset({"L3-M03"})


def _resend_verified(repository: Any, job: Any, request: Any, *, now: datetime) -> int:
    """Re-send the materialization message of every VERIFIED route of an external store.

    Page checkpoints of those routes are cleared, otherwise the store would skip every page it
    believes it already wrote. Graph writes are idempotent (MERGE) and the attempt number is
    unchanged, so the identical result that comes back is acknowledged as UNCHANGED: job,
    routes, receipts and heads are not modified. Event ids include the resync id, so a later
    REPAIR sends the messages again.
    """
    from .coordinate import _route_message

    reference = repository.get_reference_receipt(job.job_id)
    if reference is None:
        return 0
    outbox = tuple(
        replace(
            message,
            event_id=canonical_hash(
                "L3-M04-ROUTE-REPAIR-V1", (route.route_key, route.attempt, request.resync_id)
            ),
        )
        for route in repository.routes_of_job(job.job_id)
        if route.state == RouteState.VERIFIED and route.store_module in RESENT_STORES
        for message in (_route_message(job, route, reference),)
    )
    repository.reset_checkpoints(job.job_id, tuple(m.aggregate_id for m in outbox))
    repository.enqueue_outbox(outbox, now)
    return len(outbox)


__all__ = [
    "FEED_CURSOR_KIND",
    "ApplyManifestLifecycle",
    "ProcessResyncRequests",
    "SyncPublishedManifests",
    "SyncSummary",
]
