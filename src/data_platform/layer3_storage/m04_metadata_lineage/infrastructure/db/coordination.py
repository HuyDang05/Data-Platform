"""PostgreSQL implementation of the L3-M04 coordination port (SQLite-compatible for tests)."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import Table, and_, bindparam, delete, func, or_, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import CursorResult, RowMapping
from sqlalchemy.orm import Session, sessionmaker

from ...domain.checkpoints import LeaseFence
from ...domain.errors import IntegrityError, StaleFenceError
from ...domain.jobs import EntryState, JobState
from ...domain.manifests import canonical_hash
from ...domain.membership import HeadCandidate, MaterializedHead
from ...domain.reference_receipts import ReferenceReceipt
from ...domain.routing import (
    PENDING_ROUTE_STATES,
    CoordinatedJob,
    EntryKey,
    EntryRecord,
    JobPhase,
    PlanBatch,
    RouteRecord,
    RouteState,
    materialized_edge,
    store_object_node,
)
from ...ports.coordination import ClaimedWork, OutboxEntry, ResyncRequest
from .cursors import SignedCursorCodec
from .models import (
    CATALOG,
    CHECKPOINTS,
    EVIDENCE,
    HEADS,
    JOB_REFERENCES,
    JOBS,
    LINEAGE_EDGES,
    MANIFEST_ENTRIES,
    MANIFESTS,
    OMISSIONS,
    OUTBOX,
    RECEIPTS,
    RECONCILIATION_CURSORS,
    REFERENCE_RECEIPTS,
    RESYNC_REQUESTS,
    ROUTES,
    SOURCE_REFERENCES,
    STORE_RESULTS,
)
from .repositories import SqlCatalogRepository

_CHUNK = 1000
_COORDINATOR_PHASES = ("PLANNING", "ISSUING", "DISPATCHING")
HEAD_REVOCATION_KIND = "L3-M04-HEAD-REVOCATION"


def _revocation_marker(manifest_id: str, manifest_version: int) -> str:
    return f"{manifest_id}:{manifest_version}"


def insert_ignore(session: Session, table: Table, rows: Sequence[Mapping[str, Any]]) -> None:
    """Idempotent bulk insert: rows that already exist (by any unique key) are skipped."""
    if not rows:
        return
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        statement: Any = postgresql.insert(table).on_conflict_do_nothing()
    elif dialect == "sqlite":
        statement = sqlite.insert(table).on_conflict_do_nothing()
    else:  # pragma: no cover - only the two supported dialects exist
        raise RuntimeError("UNSUPPORTED_CATALOG_DIALECT")
    for start in range(0, len(rows), _CHUNK):
        session.execute(statement, list(rows[start : start + _CHUNK]))


def _rowcount(result: object) -> int:
    return int(cast(CursorResult[Any], result).rowcount)


class SqlCoordinationRepository(SqlCatalogRepository):
    def __init__(self, session: Session, cursor_codec: SignedCursorCodec | None = None) -> None:
        super().__init__(session, cursor_codec)

    # -- job lease -------------------------------------------------------------------
    def claim_work(self, owner: str, now: datetime, duration: timedelta) -> ClaimedWork | None:
        runnable = or_(
            JOBS.c.state == JobState.PENDING.value,
            and_(
                JOBS.c.state == JobState.FAILED_RETRYABLE.value,
                or_(JOBS.c.next_retry_at.is_(None), JOBS.c.next_retry_at <= now),
            ),
            and_(
                JOBS.c.state == JobState.RUNNING.value,
                or_(JOBS.c.phase.is_(None), JOBS.c.phase.in_(_COORDINATOR_PHASES)),
            ),
        )
        row = (
            self._session.execute(
                select(JOBS)
                .where(
                    runnable,
                    or_(JOBS.c.lease_expires_at.is_(None), JOBS.c.lease_expires_at <= now),
                )
                .order_by(JOBS.c.created_at, JOBS.c.job_id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        previous = JobState(row["state"])
        attempt = int(row["attempt"]) + (1 if previous == JobState.FAILED_RETRYABLE else 0)
        phase = (
            JobPhase.DISPATCHING.value
            if previous == JobState.FAILED_RETRYABLE
            else (row["phase"] or JobPhase.PLANNING.value)
        )
        revision, fence = int(row["lease_revision"]) + 1, int(row["fence"]) + 1
        expiry = now + duration
        result = self._session.execute(
            update(JOBS)
            .where(JOBS.c.job_id == row["job_id"], JOBS.c.fence == row["fence"])
            .values(
                state=JobState.RUNNING.value,
                phase=phase,
                attempt=attempt,
                lease_owner=owner,
                lease_revision=revision,
                fence=fence,
                lease_expires_at=expiry,
                next_retry_at=None,
                safe_error_code=None,
                updated_at=now,
            )
        )
        if _rowcount(result) != 1:
            return None
        return ClaimedWork(row["job_id"], previous, LeaseFence(owner, revision, fence, expiry))

    def hold_lease(
        self, job_id: str, lease: LeaseFence, now: datetime, duration: timedelta
    ) -> LeaseFence:
        expiry = now + duration
        result = self._session.execute(
            update(JOBS)
            .where(
                JOBS.c.job_id == job_id,
                JOBS.c.lease_owner == lease.owner,
                JOBS.c.fence == lease.fence,
                JOBS.c.state == JobState.RUNNING.value,
            )
            .values(lease_expires_at=expiry, updated_at=now)
        )
        if _rowcount(result) != 1:
            raise StaleFenceError()
        return LeaseFence(lease.owner, lease.revision, lease.fence, expiry)

    def release_lease(self, job_id: str, lease: LeaseFence, now: datetime) -> None:
        self._session.execute(
            update(JOBS)
            .where(
                JOBS.c.job_id == job_id,
                JOBS.c.lease_owner == lease.owner,
                JOBS.c.fence == lease.fence,
            )
            .values(lease_expires_at=now)
        )

    def job_snapshot(self, job_id: str, *, for_update: bool = False) -> CoordinatedJob:
        query = select(JOBS).where(JOBS.c.job_id == job_id)
        if for_update:
            query = query.with_for_update()
        job = self._session.execute(query).mappings().one_or_none()
        if job is None:
            raise LookupError("L3_M04_JOB_NOT_FOUND")
        manifest = (
            self._session.execute(
                select(MANIFESTS).where(
                    MANIFESTS.c.organization_id == job["organization_id"],
                    MANIFESTS.c.manifest_id == job["manifest_id"],
                    MANIFESTS.c.manifest_version == job["manifest_version"],
                    MANIFESTS.c.manifest_checksum == job["manifest_checksum"],
                )
            )
            .mappings()
            .one()
        )
        return CoordinatedJob(
            job["job_id"],
            job["organization_id"],
            job["manifest_id"],
            int(job["manifest_version"]),
            job["manifest_checksum"],
            manifest["scope_key"],
            JobState(job["state"]),
            JobPhase(job["phase"] or JobPhase.PLANNING.value),
            int(job["attempt"]),
            int(job["planned_entry_count"] or 0),
            manifest["lifecycle"],
            manifest["completeness"],
            manifest["lineage_root"],
            manifest["entry_root"],
        )

    def set_phase(
        self, job_id: str, phase: JobPhase, now: datetime, *, planned: bool = False
    ) -> None:
        values: dict[str, object] = {"phase": phase.value, "updated_at": now}
        if planned:
            values["planned_at"] = now
        self._session.execute(update(JOBS).where(JOBS.c.job_id == job_id).values(**values))

    def finish_job(
        self,
        job_id: str,
        state: JobState,
        phase: JobPhase,
        now: datetime,
        *,
        next_retry_at: datetime | None = None,
        safe_error_code: str | None = None,
    ) -> None:
        current = self.job_snapshot(job_id)
        if state != current.state and state not in _ALLOWED.get(current.state, frozenset()):
            raise ValueError("ILLEGAL_JOB_TRANSITION")
        self._session.execute(
            update(JOBS)
            .where(JOBS.c.job_id == job_id, JOBS.c.state == current.state.value)
            .values(
                state=state.value,
                phase=phase.value,
                next_retry_at=next_retry_at,
                safe_error_code=safe_error_code,
                updated_at=now,
            )
        )

    # -- planning --------------------------------------------------------------------
    def entry_page(self, job: CoordinatedJob, offset: int, limit: int) -> tuple[EntryRecord, ...]:
        rows = self._session.execute(
            select(MANIFEST_ENTRIES)
            .where(
                MANIFEST_ENTRIES.c.organization_id == job.organization_id,
                MANIFEST_ENTRIES.c.manifest_id == job.manifest_id,
                MANIFEST_ENTRIES.c.manifest_version == job.manifest_version,
            )
            .order_by(
                MANIFEST_ENTRIES.c.group_kind,
                MANIFEST_ENTRIES.c.artifact_id,
                MANIFEST_ENTRIES.c.artifact_version,
            )
            .offset(offset)
            .limit(limit)
        ).mappings()
        return tuple(
            EntryRecord(
                row["group_kind"],
                row["artifact_id"],
                int(row["artifact_version"]),
                row["artifact_checksum"],
                bool(row["accepted"]),
                bool(row["applicable"]),
                row["producer_module"],
                tuple(row["source_reference_ids"] or ()),
                tuple(row["evidence_reference_ids"] or ()),
            )
            for row in rows
        )

    def save_plan(self, job: CoordinatedJob, plan: PlanBatch, now: datetime) -> None:
        org = job.organization_id
        insert_ignore(
            self._session,
            SOURCE_REFERENCES,
            [
                {
                    "organization_id": org,
                    "source_reference_id": item.reference_id,
                    "reference_version": 1,
                    "reference_checksum": canonical_hash(
                        "L3-M04-SOURCE-REFERENCE-V1", (org, item.reference_id)
                    ),
                    # Provider identity is resolved from Layer 1 later; never fabricated here.
                    "provider": "UNRESOLVED",
                    "source_asset_id": item.reference_id,
                    "availability": {"provider_identity": "NOT_PROVIDED"},
                    "safe_values": {},
                    "verified_at": None,
                }
                for item in plan.references
                if item.kind == "SOURCE"
            ],
        )
        insert_ignore(
            self._session,
            EVIDENCE,
            [
                {
                    "organization_id": org,
                    "evidence_id": item.reference_id,
                    "evidence_version": 1,
                    "evidence_checksum": canonical_hash(
                        "L3-M04-EVIDENCE-POINTER-V1", (org, item.reference_id)
                    ),
                    "evidence_kind": "LAYER2_EVIDENCE",
                    "support_role": "SUPPORTS",
                    "catalog_object_id": None,
                    "source_reference_id": None,
                    "locator": {},
                    "state": "REFERENCED",
                    "missing_codes": [],
                }
                for item in plan.references
                if item.kind == "EVIDENCE"
            ],
        )
        insert_ignore(
            self._session,
            JOB_REFERENCES,
            [
                {
                    "job_id": job.job_id,
                    "reference_id": item.reference_id,
                    "organization_id": org,
                    "reference_kind": item.kind,
                    "declared": item.declared,
                    "registered_at": now,
                }
                for item in plan.references
            ],
        )
        insert_ignore(self._session, LINEAGE_EDGES, [_edge_row(org, edge) for edge in plan.edges])
        insert_ignore(
            self._session,
            ROUTES,
            [
                {
                    "route_key": route.route_key,
                    "job_id": route.job_id,
                    "store_module": route.store_module,
                    "group_kind": route.group_kind,
                    "producer_module": route.producer_module,
                    "artifact_id": route.artifact_id,
                    "artifact_version": route.artifact_version,
                    "artifact_checksum": route.artifact_checksum,
                    "state": route.state.value,
                    "attempt": route.attempt,
                    "updated_at": now,
                }
                for route in plan.routes
            ],
        )
        if plan.omitted:
            self.update_entry_states(job, dict.fromkeys(plan.omitted, EntryState.OMITTED))
        result = self._session.execute(
            update(JOBS)
            .where(
                JOBS.c.job_id == job.job_id,
                JOBS.c.planned_entry_count == job.planned_entry_count,
            )
            .values(planned_entry_count=job.planned_entry_count + plan.entry_count, updated_at=now)
        )
        if _rowcount(result) != 1:
            raise StaleFenceError("PLANNING_CURSOR_MOVED")

    def iter_reference_ids(self, job_id: str, kind: str | None = None) -> Iterator[str]:
        query = select(JOB_REFERENCES.c.reference_id).where(
            JOB_REFERENCES.c.job_id == job_id, JOB_REFERENCES.c.declared.is_(True)
        )
        if kind is not None:
            query = query.where(JOB_REFERENCES.c.reference_kind == kind)
        yield from (
            str(value)
            for value in self._session.execute(
                query.order_by(JOB_REFERENCES.c.reference_id)
            ).scalars()
        )

    def save_reference_receipt(self, receipt: ReferenceReceipt, now: datetime) -> None:
        insert_ignore(
            self._session,
            REFERENCE_RECEIPTS,
            [
                {
                    "receipt_id": receipt.receipt_id,
                    "job_id": receipt.job_id,
                    "organization_id": receipt.organization_id,
                    "manifest_id": receipt.manifest_id,
                    "manifest_version": receipt.manifest_version,
                    "manifest_checksum": receipt.manifest_checksum,
                    "reference_root": receipt.reference_root,
                    "reference_count": receipt.reference_count,
                    "evidence_root": receipt.evidence_root,
                    "declared_lineage_root": receipt.declared_lineage_root,
                    "required_links_complete": receipt.required_links_complete,
                    "receipt_checksum": receipt.receipt_checksum,
                    "state": receipt.state,
                    "issued_at": now,
                }
            ],
        )
        stored = self.get_reference_receipt(receipt.job_id)
        if stored is None or stored.receipt_checksum != receipt.receipt_checksum:
            raise IntegrityError("REFERENCE_RECEIPT_CONFLICT")

    def get_reference_receipt(self, job_id: str) -> ReferenceReceipt | None:
        row = (
            self._session.execute(
                select(REFERENCE_RECEIPTS).where(REFERENCE_RECEIPTS.c.job_id == job_id)
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return ReferenceReceipt(
            row["receipt_id"],
            row["job_id"],
            row["organization_id"],
            row["manifest_id"],
            int(row["manifest_version"]),
            row["manifest_checksum"],
            row["reference_root"],
            int(row["reference_count"]),
            row["evidence_root"],
            row["declared_lineage_root"],
            bool(row["required_links_complete"]),
            row["receipt_checksum"],
            row["state"],
        )

    # -- dispatch and results --------------------------------------------------------
    def routes_in_state(
        self,
        job_id: str,
        state: RouteState,
        limit: int,
        *,
        exclude_groups: frozenset[str] = frozenset(),
        exclude_stores: frozenset[str] = frozenset(),
    ) -> tuple[RouteRecord, ...]:
        entry = MANIFEST_ENTRIES.c
        held = (ROUTES.c.group_kind.not_in(sorted(exclude_groups)),) if exclude_groups else ()
        if exclude_stores:
            held = (*held, ROUTES.c.store_module.not_in(sorted(exclude_stores)))
        rows = self._session.execute(
            select(ROUTES, entry.source_reference_ids)
            .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
            .outerjoin(
                MANIFEST_ENTRIES,
                and_(
                    entry.organization_id == JOBS.c.organization_id,
                    entry.manifest_id == JOBS.c.manifest_id,
                    entry.manifest_version == JOBS.c.manifest_version,
                    entry.group_kind == ROUTES.c.group_kind,
                    entry.artifact_id == ROUTES.c.artifact_id,
                    entry.artifact_version == ROUTES.c.artifact_version,
                ),
            )
            .where(ROUTES.c.job_id == job_id, ROUTES.c.state == state.value, *held)
            .order_by(ROUTES.c.route_key)
            .limit(limit)
        ).mappings()
        return tuple(
            replace(_route(row), source_reference_ids=tuple(row["source_reference_ids"] or ()))
            for row in rows
        )

    def pending_route_groups(self, job_id: str) -> frozenset[str]:
        rows = self._session.execute(
            select(ROUTES.c.group_kind)
            .where(
                ROUTES.c.job_id == job_id,
                ROUTES.c.state.in_(sorted(state.value for state in PENDING_ROUTE_STATES)),
            )
            .distinct()
        ).scalars()
        return frozenset(str(value) for value in rows)

    def route_group_states(
        self, job_id: str, *, exclude_pending_of: frozenset[str] = frozenset()
    ) -> frozenset[tuple[str, RouteState]]:
        """Distinct (group, state) pairs of a job, minus pending routes of excluded stores."""
        pending = sorted(state.value for state in PENDING_ROUTE_STATES)
        skip = (
            (
                ~and_(
                    ROUTES.c.store_module.in_(sorted(exclude_pending_of)),
                    ROUTES.c.state.in_(pending),
                ),
            )
            if exclude_pending_of
            else ()
        )
        rows = self._session.execute(
            select(ROUTES.c.group_kind, ROUTES.c.state)
            .where(ROUTES.c.job_id == job_id, *skip)
            .distinct()
        ).all()
        return frozenset((str(group), RouteState(str(state))) for group, state in rows)

    def queue_routes(
        self, routes: tuple[RouteRecord, ...], outbox: tuple[OutboxEntry, ...], now: datetime
    ) -> None:
        insert_ignore(
            self._session,
            OUTBOX,
            [
                {
                    "event_id": entry.event_id,
                    "organization_id": entry.organization_id,
                    "event_type": entry.event_type,
                    "aggregate_id": entry.aggregate_id,
                    "payload": entry.payload,
                    "state": "PENDING",
                    "available_at": now,
                    "published_at": None,
                }
                for entry in outbox
            ],
        )
        keys = [route.route_key for route in routes]
        for start in range(0, len(keys), _CHUNK):
            self._session.execute(
                update(ROUTES)
                .where(
                    ROUTES.c.route_key.in_(keys[start : start + _CHUNK]),
                    ROUTES.c.state == RouteState.PLANNED.value,
                )
                .values(state=RouteState.QUEUED.value, updated_at=now)
            )

    def reset_checkpoints(self, job_id: str, route_keys: tuple[str, ...]) -> int:
        """Forget page progress of routes so a store that lost its data is written from page 1."""
        result = self._session.execute(
            delete(CHECKPOINTS).where(
                CHECKPOINTS.c.job_id == job_id, CHECKPOINTS.c.route_key.in_(route_keys)
            )
        )
        return _rowcount(result)

    def enqueue_outbox(self, outbox: tuple[OutboxEntry, ...], now: datetime) -> None:
        """Add outbox messages without touching route states (operator REPAIR re-send)."""
        insert_ignore(
            self._session,
            OUTBOX,
            [
                {
                    "event_id": entry.event_id,
                    "organization_id": entry.organization_id,
                    "event_type": entry.event_type,
                    "aggregate_id": entry.aggregate_id,
                    "payload": entry.payload,
                    "state": "PENDING",
                    "available_at": now,
                    "published_at": None,
                }
                for entry in outbox
            ],
        )

    def requeue_failed_routes(self, job_id: str, now: datetime) -> int:
        result = self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.job_id == job_id,
                ROUTES.c.state == RouteState.FAILED_RETRYABLE.value,
            )
            .values(
                state=RouteState.PLANNED.value,
                attempt=ROUTES.c.attempt + 1,
                safe_error_code=None,
                updated_at=now,
            )
        )
        return _rowcount(result)

    def route_for_update(
        self, organization_id: str, route_key: str, *, lock: bool = True
    ) -> RouteRecord | None:
        query = (
            select(ROUTES)
            .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
            .where(ROUTES.c.route_key == route_key, JOBS.c.organization_id == organization_id)
        )
        if lock:
            query = query.with_for_update(of=ROUTES)
        row = self._session.execute(query).mappings().one_or_none()
        return None if row is None else _route(row)

    def routes_by_keys(self, keys: set[tuple[str, str]]) -> dict[tuple[str, str], RouteRecord]:
        """Route rows by (organization, route key), tenant-checked through the job."""
        found: dict[tuple[str, str], RouteRecord] = {}
        by_org: dict[str, list[str]] = {}
        for org, key in keys:
            by_org.setdefault(org, []).append(key)
        for org, route_keys in by_org.items():
            for start in range(0, len(route_keys), _CHUNK):
                rows = self._session.execute(
                    select(ROUTES)
                    .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
                    .where(
                        ROUTES.c.route_key.in_(route_keys[start : start + _CHUNK]),
                        JOBS.c.organization_id == org,
                    )
                ).mappings()
                for row in rows:
                    found[(org, str(row["route_key"]))] = _route(row)
        return found

    def record_routes(
        self,
        outcomes: Sequence[tuple[str, RouteState, int | None, str | None, str | None, int]],
        now: datetime,
        *,
        unless_states: frozenset[RouteState] = frozenset(),
    ) -> set[str]:
        """``record_route`` as one CAS batch; returns the route keys actually recorded.

        Each row only changes while it still has the expected attempt and is not terminal; the
        rows stamped with this ``now`` afterwards are exactly the recorded ones.
        """
        if not outcomes:
            return set()
        statement = (
            update(ROUTES)
            .where(
                ROUTES.c.route_key == bindparam("b_key"),
                ROUTES.c.attempt == bindparam("b_attempt"),
                # explicit inequalities: an expanding NOT IN cannot run as executemany
                *(ROUTES.c.state != state.value for state in sorted(unless_states)),
            )
            .values(
                state=bindparam("b_state"),
                item_count=bindparam("b_count"),
                item_root=bindparam("b_root"),
                safe_error_code=bindparam("b_error"),
                updated_at=now,
            )
        )
        self._session.execute(
            statement,
            [
                {
                    "b_key": key,
                    "b_state": state.value,
                    "b_count": count,
                    "b_root": root,
                    "b_error": error,
                    "b_attempt": attempt,
                }
                for key, state, count, root, error, attempt in outcomes
            ],
        )
        wanted = {key: (state.value, attempt) for key, state, _, _, _, attempt in outcomes}
        recorded: set[str] = set()
        keys = sorted(wanted)
        for start in range(0, len(keys), _CHUNK):
            for row in self._session.execute(
                select(ROUTES.c.route_key, ROUTES.c.state, ROUTES.c.attempt).where(
                    ROUTES.c.route_key.in_(keys[start : start + _CHUNK]),
                    ROUTES.c.updated_at == now,
                )
            ):
                if (row.state, row.attempt) == wanted[str(row.route_key)]:
                    recorded.add(str(row.route_key))
        return recorded

    def add_materialized_lineage_many(
        self, job: CoordinatedJob, items: Sequence[tuple[RouteRecord, int]], now: datetime
    ) -> None:
        """``add_materialized_lineage`` for many routes of one job (two statements)."""
        del now
        if not items:
            return
        org = job.organization_id
        insert_ignore(
            self._session,
            LINEAGE_EDGES,
            [_edge_row(org, materialized_edge(org, route)) for route, _ in items],
        )
        insert_ignore(
            self._session,
            CATALOG,
            [
                {
                    "organization_id": org,
                    "catalog_object_id": store_object_node(
                        route.store_module,
                        route.group_kind,
                        route.artifact_id,
                        route.artifact_version,
                    ),
                    "store_module": route.store_module,
                    "object_kind": route.group_kind,
                    "public_object_id": route.artifact_id,
                    "object_version": route.artifact_version,
                    "object_checksum": route.artifact_checksum,
                    "manifest_id": job.manifest_id,
                    "manifest_version": job.manifest_version,
                    "state": "MATERIALIZED",
                    "safe_metadata": {"item_count": count, "route_key": route.route_key},
                }
                for route, count in items
            ],
        )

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
    ) -> bool:
        """Set a route outcome; with conditions it is an atomic compare-and-set on the row."""
        conditions = [ROUTES.c.route_key == route_key]
        if expected_attempt is not None:
            conditions.append(ROUTES.c.attempt == expected_attempt)
        if unless_states:
            conditions.append(ROUTES.c.state.not_in(sorted(s.value for s in unless_states)))
        result = self._session.execute(
            update(ROUTES)
            .where(*conditions)
            .values(
                state=state.value,
                item_count=item_count,
                item_root=item_root,
                safe_error_code=safe_error_code,
                updated_at=now,
            )
        )
        return _rowcount(result) == 1

    def routes_of_job(self, job_id: str) -> tuple[RouteRecord, ...]:
        rows = self._session.execute(
            select(ROUTES).where(ROUTES.c.job_id == job_id).order_by(ROUTES.c.route_key)
        ).mappings()
        return tuple(_route(row) for row in rows)

    def add_materialized_lineage(
        self, job: CoordinatedJob, route: RouteRecord, item_count: int, now: datetime
    ) -> None:
        del now
        org = job.organization_id
        insert_ignore(self._session, LINEAGE_EDGES, [_edge_row(org, materialized_edge(org, route))])
        insert_ignore(
            self._session,
            CATALOG,
            [
                {
                    "organization_id": org,
                    "catalog_object_id": store_object_node(
                        route.store_module,
                        route.group_kind,
                        route.artifact_id,
                        route.artifact_version,
                    ),
                    "store_module": route.store_module,
                    "object_kind": route.group_kind,
                    "public_object_id": route.artifact_id,
                    "object_version": route.artifact_version,
                    "object_checksum": route.artifact_checksum,
                    "manifest_id": job.manifest_id,
                    "manifest_version": job.manifest_version,
                    "state": "MATERIALIZED",
                    "safe_metadata": {"item_count": item_count, "route_key": route.route_key},
                }
            ],
        )

    def update_entry_states(
        self, job: CoordinatedJob, states: Mapping[EntryKey, EntryState]
    ) -> None:
        if not states:
            return
        statement = (
            update(MANIFEST_ENTRIES)
            .where(
                MANIFEST_ENTRIES.c.organization_id == bindparam("b_org"),
                MANIFEST_ENTRIES.c.manifest_id == bindparam("b_manifest"),
                MANIFEST_ENTRIES.c.manifest_version == bindparam("b_version"),
                MANIFEST_ENTRIES.c.group_kind == bindparam("b_group"),
                MANIFEST_ENTRIES.c.artifact_id == bindparam("b_artifact"),
                MANIFEST_ENTRIES.c.artifact_version == bindparam("b_artifact_version"),
            )
            .values(state=bindparam("b_state"))
        )
        rows = [
            {
                "b_org": job.organization_id,
                "b_manifest": job.manifest_id,
                "b_version": job.manifest_version,
                "b_group": group,
                "b_artifact": artifact,
                "b_artifact_version": version,
                "b_state": state.value,
            }
            for (group, artifact, version), state in states.items()
        ]
        connection = self._session.connection()
        for start in range(0, len(rows), _CHUNK):
            connection.execute(statement, rows[start : start + _CHUNK])

    def omission_counts(self, job: CoordinatedJob) -> dict[str, int]:
        rows = self._session.execute(
            select(OMISSIONS.c.group_kind, func.sum(OMISSIONS.c.omitted_count))
            .where(
                OMISSIONS.c.organization_id == job.organization_id,
                OMISSIONS.c.manifest_id == job.manifest_id,
                OMISSIONS.c.manifest_version == job.manifest_version,
            )
            .group_by(OMISSIONS.c.group_kind)
        ).all()
        return {str(group): int(count) for group, count in rows}

    # -- recovery and outbox ---------------------------------------------------------
    def stale_dispatched_routes(
        self, cutoff: datetime, limit: int, *, exclude_stores: frozenset[str] = frozenset()
    ) -> tuple[tuple[str, str], ...]:
        conditions = [
            ROUTES.c.state == RouteState.DISPATCHED.value,
            ROUTES.c.updated_at < cutoff,
            JOBS.c.state == JobState.RUNNING.value,
        ]
        if exclude_stores:
            conditions.append(ROUTES.c.store_module.not_in(sorted(exclude_stores)))
        rows = self._session.execute(
            select(ROUTES.c.job_id, ROUTES.c.route_key)
            .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
            .where(*conditions)
            .order_by(ROUTES.c.updated_at)
            .limit(limit)
        ).all()
        return tuple((str(job_id), str(key)) for job_id, key in rows)

    def mark_route_timeout(self, route_key: str, cutoff: datetime, now: datetime) -> bool:
        result = self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.route_key == route_key,
                ROUTES.c.state == RouteState.DISPATCHED.value,
                ROUTES.c.updated_at < cutoff,
            )
            .values(
                state=RouteState.FAILED_RETRYABLE.value,
                safe_error_code="ROUTE_TIMEOUT",
                updated_at=now,
            )
        )
        return _rowcount(result) == 1

    def waiting_job_ids(self, limit: int) -> tuple[str, ...]:
        rows = self._session.execute(
            select(JOBS.c.job_id)
            .where(
                JOBS.c.state == JobState.RUNNING.value,
                JOBS.c.phase == JobPhase.WAITING.value,
            )
            .order_by(JOBS.c.updated_at)
            .limit(limit)
        ).scalars()
        return tuple(str(value) for value in rows)

    def dispatched_counts_by_store(self) -> dict[str, int]:
        """Routes handed to the broker and not yet answered, per store (all jobs)."""
        rows = self._session.execute(
            select(ROUTES.c.store_module, func.count())
            .where(ROUTES.c.state == RouteState.DISPATCHED.value)
            .group_by(ROUTES.c.store_module)
        ).all()
        return {str(store): int(count) for store, count in rows}

    def stores_with_results_since(self, since: datetime) -> frozenset[str]:
        """Stores that answered a route recently (a timeout is not a store result)."""
        rows = self._session.execute(
            select(ROUTES.c.store_module)
            .where(
                ROUTES.c.state.in_([RouteState.VERIFIED.value, RouteState.FAILED_INTEGRITY.value]),
                ROUTES.c.updated_at >= since,
            )
            .distinct()
        ).scalars()
        return frozenset(str(value) for value in rows)

    def pending_outbox(
        self, now: datetime, limit: int, *, store_module: str | None = None
    ) -> tuple[OutboxEntry, ...]:
        statement = select(OUTBOX).where(OUTBOX.c.state == "PENDING", OUTBOX.c.available_at <= now)
        if store_module is not None:  # every dispatch row's aggregate is its route key
            statement = statement.join(ROUTES, ROUTES.c.route_key == OUTBOX.c.aggregate_id).where(
                ROUTES.c.store_module == store_module
            )
        rows = self._session.execute(
            statement.order_by(OUTBOX.c.available_at, OUTBOX.c.event_id)
            .limit(limit)
            .with_for_update(skip_locked=True, of=OUTBOX)
        ).mappings()
        return tuple(
            OutboxEntry(
                row["event_id"],
                row["organization_id"],
                row["event_type"],
                row["aggregate_id"],
                dict(row["payload"]),
            )
            for row in rows
        )

    def mark_outbox_published(self, entry: OutboxEntry, now: datetime) -> None:
        self._session.execute(
            update(OUTBOX)
            .where(OUTBOX.c.event_id == entry.event_id)
            .values(state="PUBLISHED", published_at=now)
        )
        self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.route_key == entry.aggregate_id,
                ROUTES.c.state == RouteState.QUEUED.value,
            )
            .values(state=RouteState.DISPATCHED.value, updated_at=now)
        )

    def mark_outbox_published_many(self, entries: Sequence[OutboxEntry], now: datetime) -> None:
        """``mark_outbox_published`` for a whole relay batch in two statements.

        A bundle row dispatches every route it carries, not only its aggregate route.
        """
        if not entries:
            return
        route_keys: list[str] = []
        for entry in entries:
            route_keys.append(entry.aggregate_id)
            for message in entry.payload.get("routes", ()) or ():
                route_keys.append(str(message["route_id"]))
        self._session.execute(
            update(OUTBOX)
            .where(OUTBOX.c.event_id.in_([entry.event_id for entry in entries]))
            .values(state="PUBLISHED", published_at=now)
        )
        self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.route_key.in_(sorted(set(route_keys))),
                ROUTES.c.state == RouteState.QUEUED.value,
            )
            .values(state=RouteState.DISPATCHED.value, updated_at=now)
        )

    def defer_outbox(self, event_id: str, until: datetime) -> None:
        self._session.execute(
            update(OUTBOX).where(OUTBOX.c.event_id == event_id).values(available_at=until)
        )

    # -- manifest lifecycle, reconciliation feed and resync --------------------------
    def job_id_for_manifest(
        self, organization_id: str, manifest_id: str, version: int
    ) -> str | None:
        value = self._session.execute(
            select(JOBS.c.job_id).where(
                JOBS.c.organization_id == organization_id,
                JOBS.c.manifest_id == manifest_id,
                JOBS.c.manifest_version == version,
            )
        ).scalar_one_or_none()
        return None if value is None else str(value)

    def published_manifests(self, organization_id: str, limit: int) -> tuple[tuple[str, int], ...]:
        rows = self._session.execute(
            select(MANIFESTS.c.manifest_id, MANIFESTS.c.manifest_version)
            .where(
                MANIFESTS.c.organization_id == organization_id,
                MANIFESTS.c.lifecycle == "PUBLISHED",
            )
            .order_by(MANIFESTS.c.manifest_id, MANIFESTS.c.manifest_version)
            .limit(limit)
        ).tuples()
        return tuple((str(manifest_id), int(version)) for manifest_id, version in rows)

    def cancel_job_outbox(self, job_id: str, now: datetime) -> int:
        routes = select(ROUTES.c.route_key).where(ROUTES.c.job_id == job_id)
        result = self._session.execute(
            update(OUTBOX)
            .where(OUTBOX.c.state == "PENDING", OUTBOX.c.aggregate_id.in_(routes))
            .values(state="CANCELLED", published_at=now)
        )
        return _rowcount(result)

    def feed_cursor(self, organization_id: str, kind: str) -> str | None:
        value = self._session.execute(
            select(RECONCILIATION_CURSORS.c.opaque_cursor).where(
                RECONCILIATION_CURSORS.c.organization_id == organization_id,
                RECONCILIATION_CURSORS.c.cursor_kind == kind,
                RECONCILIATION_CURSORS.c.partition_key == "*",
            )
        ).scalar_one_or_none()
        return None if value is None else str(value)

    def save_feed_cursor(
        self, organization_id: str, kind: str, cursor: str | None, now: datetime
    ) -> None:
        key = (
            RECONCILIATION_CURSORS.c.organization_id == organization_id,
            RECONCILIATION_CURSORS.c.cursor_kind == kind,
            RECONCILIATION_CURSORS.c.partition_key == "*",
        )
        updated = self._session.execute(
            update(RECONCILIATION_CURSORS)
            .where(*key)
            .values(opaque_cursor=cursor, last_success_at=now, safe_error_code=None)
        )
        if _rowcount(updated) == 0:
            insert_ignore(
                self._session,
                RECONCILIATION_CURSORS,
                [
                    {
                        "organization_id": organization_id,
                        "cursor_kind": kind,
                        "partition_key": "*",
                        "opaque_cursor": cursor,
                        "lease_revision": 0,
                        "fence": 0,
                        "last_success_at": now,
                    }
                ],
            )

    def claim_resyncs(self, now: datetime, limit: int) -> tuple[ResyncRequest, ...]:
        rows = (
            self._session.execute(
                select(RESYNC_REQUESTS)
                .where(RESYNC_REQUESTS.c.state == "ACCEPTED")
                .order_by(RESYNC_REQUESTS.c.created_at, RESYNC_REQUESTS.c.resync_id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .all()
        )
        claimed: list[ResyncRequest] = []
        for row in rows:
            self._session.execute(
                update(RESYNC_REQUESTS)
                .where(
                    RESYNC_REQUESTS.c.resync_id == row["resync_id"],
                    RESYNC_REQUESTS.c.state == "ACCEPTED",
                )
                .values(state="RUNNING")
            )
            selector = dict(row["selector"] or {})
            claimed.append(
                ResyncRequest(
                    str(row["resync_id"]),
                    str(row["organization_id"]),
                    str(row["mode"]),
                    selector.get("scope_key"),
                    selector.get("manifest_id"),
                )
            )
        return tuple(claimed)

    def finish_resync(
        self, resync_id: str, state: str, now: datetime, safe_error_code: str | None = None
    ) -> None:
        self._session.execute(
            update(RESYNC_REQUESTS)
            .where(RESYNC_REQUESTS.c.resync_id == resync_id)
            .values(state=state, finished_at=now, safe_error_code=safe_error_code)
        )

    def latest_job(
        self, organization_id: str, *, manifest_id: str | None, scope_key: str | None
    ) -> str | None:
        query = (
            select(JOBS.c.job_id)
            .join(
                MANIFESTS,
                and_(
                    MANIFESTS.c.organization_id == JOBS.c.organization_id,
                    MANIFESTS.c.manifest_id == JOBS.c.manifest_id,
                    MANIFESTS.c.manifest_version == JOBS.c.manifest_version,
                ),
            )
            .where(JOBS.c.organization_id == organization_id)
        )
        if manifest_id is not None:
            query = query.where(JOBS.c.manifest_id == manifest_id)
        if scope_key is not None:
            query = query.where(MANIFESTS.c.scope_key == scope_key)
        value = self._session.execute(
            query.order_by(JOBS.c.manifest_version.desc(), JOBS.c.job_id).limit(1)
        ).scalar_one_or_none()
        return None if value is None else str(value)

    # -- current heads and store visibility -----------------------------------------
    def head_candidates(self, limit: int) -> tuple[HeadCandidate, ...]:
        """Per scope, the newest COMPLETED + PUBLISHED manifest above the current head."""
        rows = (
            self._session.execute(
                select(
                    JOBS.c.organization_id,
                    MANIFESTS.c.scope_key,
                    JOBS.c.manifest_id,
                    JOBS.c.manifest_version,
                    JOBS.c.manifest_checksum,
                    RECEIPTS.c.receipt_id,
                    RECEIPTS.c.receipt_checksum,
                )
                .join(
                    MANIFESTS,
                    and_(
                        MANIFESTS.c.organization_id == JOBS.c.organization_id,
                        MANIFESTS.c.manifest_id == JOBS.c.manifest_id,
                        MANIFESTS.c.manifest_version == JOBS.c.manifest_version,
                        MANIFESTS.c.manifest_checksum == JOBS.c.manifest_checksum,
                    ),
                )
                .join(RECEIPTS, RECEIPTS.c.job_id == JOBS.c.job_id)
                .outerjoin(
                    HEADS,
                    and_(
                        HEADS.c.organization_id == JOBS.c.organization_id,
                        HEADS.c.scope_key == MANIFESTS.c.scope_key,
                    ),
                )
                .where(
                    JOBS.c.state == JobState.COMPLETED.value,
                    RECEIPTS.c.state == "COMPLETED",
                    MANIFESTS.c.lifecycle == "PUBLISHED",
                    or_(
                        HEADS.c.manifest_version.is_(None),
                        HEADS.c.manifest_version < JOBS.c.manifest_version,
                    ),
                )
                .order_by(
                    JOBS.c.organization_id,
                    MANIFESTS.c.scope_key,
                    JOBS.c.manifest_version.desc(),
                )
                .limit(limit * 4)
            )
            .mappings()
            .all()
        )
        newest: dict[tuple[str, str], HeadCandidate] = {}
        for row in rows:
            key = (str(row["organization_id"]), str(row["scope_key"]))
            if key not in newest:
                newest[key] = HeadCandidate(
                    key[0],
                    key[1],
                    str(row["manifest_id"]),
                    int(row["manifest_version"]),
                    str(row["manifest_checksum"]),
                    str(row["receipt_id"]),
                    str(row["receipt_checksum"]),
                    True,
                )
        return tuple(newest.values())[:limit]

    def verified_stores(self, receipt_id: str) -> tuple[str, ...]:
        rows = self._session.execute(
            select(STORE_RESULTS.c.store_module)
            .where(STORE_RESULTS.c.receipt_id == receipt_id, STORE_RESULTS.c.state == "VERIFIED")
            .order_by(STORE_RESULTS.c.store_module)
        ).scalars()
        return tuple(str(value) for value in rows)

    def revoked_heads(self, limit: int) -> tuple[MaterializedHead, ...]:
        """Current heads whose manifest was revoked and whose store revocation is not recorded."""
        marker = RECONCILIATION_CURSORS.c
        rows = (
            self._session.execute(
                select(HEADS, marker.opaque_cursor)
                .join(
                    MANIFESTS,
                    and_(
                        MANIFESTS.c.organization_id == HEADS.c.organization_id,
                        MANIFESTS.c.manifest_id == HEADS.c.manifest_id,
                        MANIFESTS.c.manifest_version == HEADS.c.manifest_version,
                    ),
                )
                .outerjoin(
                    RECONCILIATION_CURSORS,
                    and_(
                        marker.organization_id == HEADS.c.organization_id,
                        marker.cursor_kind == HEAD_REVOCATION_KIND,
                        marker.partition_key == HEADS.c.scope_key,
                    ),
                )
                .where(MANIFESTS.c.lifecycle == "REVOKED")
                .order_by(HEADS.c.organization_id, HEADS.c.scope_key)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        return tuple(
            MaterializedHead(
                row["organization_id"],
                row["scope_key"],
                row["manifest_id"],
                row["manifest_version"],
                row["manifest_checksum"],
                row["receipt_id"],
                row["receipt_checksum"],
                row["head_token"],
            )
            for row in rows
            if row["opaque_cursor"]
            != _revocation_marker(row["manifest_id"], row["manifest_version"])
        )

    def current_heads(self, limit: int) -> tuple[MaterializedHead, ...]:
        """Current heads of manifests that are not revoked (store visibility healing)."""
        rows = (
            self._session.execute(
                select(HEADS)
                .join(
                    MANIFESTS,
                    and_(
                        MANIFESTS.c.organization_id == HEADS.c.organization_id,
                        MANIFESTS.c.manifest_id == HEADS.c.manifest_id,
                        MANIFESTS.c.manifest_version == HEADS.c.manifest_version,
                    ),
                )
                .where(MANIFESTS.c.lifecycle != "REVOKED")
                .order_by(HEADS.c.organization_id, HEADS.c.scope_key)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        return tuple(
            MaterializedHead(
                row["organization_id"],
                row["scope_key"],
                row["manifest_id"],
                row["manifest_version"],
                row["manifest_checksum"],
                row["receipt_id"],
                row["receipt_checksum"],
                row["head_token"],
            )
            for row in rows
        )

    def mark_head_revoked(self, head: MaterializedHead, now: datetime) -> None:
        values = {
            "opaque_cursor": _revocation_marker(head.manifest_id, head.manifest_version),
            "last_success_at": now,
            "safe_error_code": None,
        }
        key = (
            RECONCILIATION_CURSORS.c.organization_id == head.organization_id,
            RECONCILIATION_CURSORS.c.cursor_kind == HEAD_REVOCATION_KIND,
            RECONCILIATION_CURSORS.c.partition_key == head.scope_key,
        )
        updated = self._session.execute(update(RECONCILIATION_CURSORS).where(*key).values(**values))
        if _rowcount(updated) == 0:
            insert_ignore(
                self._session,
                RECONCILIATION_CURSORS,
                [
                    {
                        "organization_id": head.organization_id,
                        "cursor_kind": HEAD_REVOCATION_KIND,
                        "partition_key": head.scope_key,
                        "lease_revision": 0,
                        "fence": 0,
                        **values,
                    }
                ],
            )

    def redispatch_failed_routes(self, job_id: str, now: datetime) -> int:
        """Operator REPAIR on a RUNNING job: its failed routes are dispatched again now.

        Each route gets a new attempt so a late result of the failed attempt is STALE; a
        WAITING job goes back to DISPATCHING so the coordinator issues them. The caller holds
        the job row lock.
        """
        routes = self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.job_id == job_id,
                ROUTES.c.state.in_(
                    (RouteState.FAILED_INTEGRITY.value, RouteState.FAILED_RETRYABLE.value)
                ),
            )
            .values(
                state=RouteState.PLANNED.value,
                attempt=ROUTES.c.attempt + 1,
                safe_error_code=None,
                updated_at=now,
            )
        )
        count = _rowcount(routes)
        if count:
            self._session.execute(
                update(JOBS)
                .where(JOBS.c.job_id == job_id, JOBS.c.phase == JobPhase.WAITING.value)
                .values(phase=JobPhase.DISPATCHING.value, updated_at=now)
            )
        return count

    def rearm_job(self, job_id: str, now: datetime) -> int:
        """Operator REPAIR: failed routes become retryable and the job is claimable now.

        This deliberately bypasses the normal transition table (a terminal PARTIAL_FAILED or
        FAILED_INTEGRITY job is re-opened) and resets the retry budget; the caller holds the
        job row lock and only calls it for failed jobs.
        """
        routes = self._session.execute(
            update(ROUTES)
            .where(
                ROUTES.c.job_id == job_id,
                ROUTES.c.state.in_(
                    (RouteState.FAILED_INTEGRITY.value, RouteState.FAILED_RETRYABLE.value)
                ),
            )
            .values(state=RouteState.FAILED_RETRYABLE.value, safe_error_code=None, updated_at=now)
        )
        self._session.execute(
            update(JOBS)
            .where(JOBS.c.job_id == job_id)
            .values(
                state=JobState.FAILED_RETRYABLE.value,
                phase=JobPhase.WAITING.value,
                attempt=0,
                next_retry_at=now,
                safe_error_code=None,
                updated_at=now,
            )
        )
        return _rowcount(routes)


_ALLOWED: dict[JobState, frozenset[JobState]] = {
    JobState.PENDING: frozenset(
        {JobState.RUNNING, JobState.REVOKED, JobState.SUPERSEDED_BEFORE_SYNC}
    ),
    JobState.RUNNING: frozenset(
        {
            JobState.COMPLETED,
            JobState.PARTIAL_FAILED,
            JobState.FAILED_INTEGRITY,
            JobState.FAILED_RETRYABLE,
            JobState.REVOKED,
            JobState.SUPERSEDED_BEFORE_SYNC,
        }
    ),
    JobState.FAILED_RETRYABLE: frozenset({JobState.PENDING, JobState.REVOKED}),
}


def _route(row: RowMapping) -> RouteRecord:
    return RouteRecord(
        row["route_key"],
        row["job_id"],
        row["store_module"],
        row["group_kind"],
        row["producer_module"],
        row["artifact_id"],
        int(row["artifact_version"]),
        row["artifact_checksum"],
        RouteState(row["state"]),
        int(row["attempt"] or 0),
        None if row["item_count"] is None else int(row["item_count"]),
        row["item_root"],
    )


def _edge_row(organization_id: str, edge: Any) -> dict[str, Any]:
    return {
        "organization_id": organization_id,
        "edge_id": edge.edge_id,
        "edge_version": 1,
        "edge_checksum": edge.checksum,
        "from_type": edge.from_type,
        "from_id": edge.from_id,
        "to_type": edge.to_type,
        "to_id": edge.to_id,
        "edge_kind": edge.kind,
        "assertion_class": edge.assertion_class,
        "required": edge.required,
        "state": edge.state,
        "missing_reason": edge.missing_reason,
    }


class SqlCatalogUnitOfWork:
    """One short transaction per call: commit on success, rollback on any error."""

    def __init__(
        self, sessions: sessionmaker[Session], cursor_codec: SignedCursorCodec | None = None
    ) -> None:
        self._sessions = sessions
        self._codec = cursor_codec

    @contextmanager
    def __call__(self) -> Iterator[SqlCoordinationRepository]:
        session = self._sessions()
        try:
            yield SqlCoordinationRepository(session, self._codec)
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()


__all__ = ["SqlCatalogUnitOfWork", "SqlCoordinationRepository", "insert_ignore"]
