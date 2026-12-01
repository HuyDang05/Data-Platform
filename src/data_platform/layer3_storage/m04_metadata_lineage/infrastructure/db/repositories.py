"""Transactional PostgreSQL repository for the L3-M04 catalog."""

from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import and_, func, insert, or_, select, update
from sqlalchemy.engine import CursorResult, RowMapping
from sqlalchemy.orm import Session

from ...domain.checkpoints import LeaseFence, PageCheckpoint
from ...domain.jobs import Job, JobState
from ...domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
    Omission,
    canonical_hash,
)
from ...domain.membership import MaterializedHead
from ...domain.receipts import MaterializationReceipt
from ...domain.routing import PENDING_ROUTE_STATES, STORE_MODULES, RouteState
from ...public.v1.lineage import LineageEdgeV1, LineageNodeV1
from ...public.v1.resync import ResyncCommandV1
from ...public.v1.status import SyncJobProgressV1, SyncStoreProgressV1
from .cursors import CursorPayload, SignedCursorCodec
from .lineage_nodes import lineage_node_type, read_lineage_nodes
from .models import (
    CHECKPOINTS,
    HEADS,
    JOBS,
    LINEAGE_EDGES,
    MANIFEST_ENTRIES,
    MANIFESTS,
    OMISSIONS,
    RECEIPTS,
    RESYNC_REQUESTS,
    ROUTES,
    STORE_RESULTS,
)


class SqlCatalogRepository:
    def __init__(self, session: Session, cursor_codec: SignedCursorCodec | None = None) -> None:
        self._session = session
        self._cursor_codec = cursor_codec

    def get_manifest_slot(
        self, organization_id: str, scope_key: str, version: int
    ) -> ManifestSnapshot | None:
        row = (
            self._session.execute(
                select(MANIFESTS).where(
                    MANIFESTS.c.organization_id == organization_id,
                    MANIFESTS.c.scope_key == scope_key,
                    MANIFESTS.c.manifest_version == version,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._manifest(row)

    def _manifest(self, row: RowMapping) -> ManifestSnapshot:
        values = row
        entries = tuple(
            ManifestEntry(
                item["artifact_id"],
                item["artifact_version"],
                item["group_kind"],
                item["artifact_checksum"],
                item["accepted"],
                item["applicable"],
            )
            for item in self._session.execute(
                select(MANIFEST_ENTRIES).where(
                    MANIFEST_ENTRIES.c.organization_id == values["organization_id"],
                    MANIFEST_ENTRIES.c.manifest_id == values["manifest_id"],
                    MANIFEST_ENTRIES.c.manifest_version == values["manifest_version"],
                )
            ).mappings()
        )
        omissions = tuple(
            Omission(
                item["group_kind"],
                item["target_id"],
                item["reason_code"],
                item["omitted_count"],
                item["omitted_root"],
            )
            for item in self._session.execute(
                select(OMISSIONS).where(
                    OMISSIONS.c.organization_id == values["organization_id"],
                    OMISSIONS.c.manifest_id == values["manifest_id"],
                    OMISSIONS.c.manifest_version == values["manifest_version"],
                )
            ).mappings()
        )
        return ManifestSnapshot(
            ManifestIdentity(
                values["organization_id"],
                values["scope_key"],
                values["manifest_id"],
                values["manifest_version"],
                values["manifest_checksum"],
            ),
            values["root_run_id"],
            values["generation"],
            values["lifecycle"],
            values["completeness"],
            values["quality_report_id"],
            values["lineage_root"],
            entries,
            omissions,
        )

    def get_job_for_manifest(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> Job | None:
        row = (
            self._session.execute(
                select(JOBS).where(
                    JOBS.c.organization_id == organization_id,
                    JOBS.c.manifest_id == manifest_id,
                    JOBS.c.manifest_version == version,
                    JOBS.c.manifest_checksum == checksum,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else self._job(row)

    @staticmethod
    def _job(row: RowMapping) -> Job:
        return Job(
            row["job_id"],
            row["organization_id"],
            row["manifest_id"],
            row["manifest_version"],
            row["manifest_checksum"],
            JobState(row["state"]),
            row["attempt"],
            row["updated_at"],
        )

    def save_manifest_and_job(self, manifest: ManifestSnapshot, job: Job) -> Job:
        now = datetime.now(UTC)
        self._session.execute(
            insert(MANIFESTS).values(
                organization_id=manifest.identity.organization_id,
                scope_key=manifest.identity.scope_key,
                manifest_id=manifest.identity.manifest_id,
                manifest_version=manifest.identity.version,
                manifest_checksum=manifest.identity.checksum,
                root_run_id=manifest.root_run_id,
                generation=manifest.generation,
                lifecycle=manifest.lifecycle,
                completeness=manifest.completeness,
                quality_report_id=manifest.quality_report_id,
                lineage_root=manifest.lineage_root,
                entry_root=manifest.entry_root,
                registered_at=now,
            )
        )
        if manifest.entries:
            self._session.execute(
                insert(MANIFEST_ENTRIES),
                [
                    {
                        "organization_id": manifest.identity.organization_id,
                        "manifest_id": manifest.identity.manifest_id,
                        "manifest_version": manifest.identity.version,
                        "group_kind": item.group_kind,
                        "artifact_id": item.artifact_id,
                        "artifact_version": item.version,
                        "artifact_checksum": item.checksum,
                        "accepted": item.accepted,
                        "applicable": item.applicable,
                        "state": "PENDING",
                        "producer_module": item.producer_module,
                        "source_reference_ids": list(item.source_reference_ids),
                        "evidence_reference_ids": list(item.evidence_reference_ids),
                    }
                    for item in manifest.entries
                ],
            )
        if manifest.omissions:
            self._session.execute(
                insert(OMISSIONS),
                [
                    {
                        "organization_id": manifest.identity.organization_id,
                        "manifest_id": manifest.identity.manifest_id,
                        "manifest_version": manifest.identity.version,
                        "group_kind": item.group_kind,
                        "target_id": item.target_id,
                        "reason_code": item.reason_code,
                        "omitted_count": item.count,
                        "omitted_root": item.root,
                    }
                    for item in manifest.omissions
                ],
            )
        self._session.execute(
            insert(JOBS).values(
                job_id=job.job_id,
                organization_id=job.organization_id,
                manifest_id=job.manifest_id,
                manifest_version=job.manifest_version,
                manifest_checksum=job.manifest_checksum,
                state=job.state.value,
                attempt=job.attempt,
                lease_revision=0,
                fence=0,
                created_at=now,
                updated_at=now,
                phase="PLANNING",
                planned_entry_count=0,
            )
        )
        self._session.flush()
        return job

    def claim_job(
        self, owner: str, now: datetime, duration: timedelta
    ) -> tuple[Job, LeaseFence] | None:
        row = (
            self._session.execute(
                select(JOBS)
                .where(
                    JOBS.c.state.in_(("PENDING", "FAILED_RETRYABLE")),
                    or_(JOBS.c.next_retry_at.is_(None), JOBS.c.next_retry_at <= now),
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
        revision, fence = int(row["lease_revision"]) + 1, int(row["fence"]) + 1
        expiry = now + duration
        self._session.execute(
            update(JOBS)
            .where(
                JOBS.c.job_id == row["job_id"],
                JOBS.c.lease_revision == row["lease_revision"],
                JOBS.c.fence == row["fence"],
            )
            .values(
                state="RUNNING",
                lease_owner=owner,
                lease_revision=revision,
                fence=fence,
                lease_expires_at=expiry,
                updated_at=now,
            )
        )
        claimed = Job(
            row["job_id"],
            row["organization_id"],
            row["manifest_id"],
            row["manifest_version"],
            row["manifest_checksum"],
            JobState.RUNNING,
            row["attempt"],
            now,
        )
        return claimed, LeaseFence(owner, revision, fence, expiry)

    def get_checkpoint(self, job_id: str, route_key: str) -> PageCheckpoint | None:
        row = (
            self._session.execute(
                select(CHECKPOINTS).where(
                    CHECKPOINTS.c.job_id == job_id, CHECKPOINTS.c.route_key == route_key
                )
            )
            .mappings()
            .one_or_none()
        )
        return (
            None
            if row is None
            else PageCheckpoint(
                row["page_number"],
                row["page_checksum"],
                row["accumulated_count"],
                row["accumulated_root"],
                row["lease_revision"],
                row["fence"],
                row["recorded_at"],
            )
        )

    def save_checkpoint(self, job_id: str, route_key: str, checkpoint: PageCheckpoint) -> None:
        existing = self.get_checkpoint(job_id, route_key)
        values = {
            "page_number": checkpoint.page_number,
            "page_checksum": checkpoint.page_checksum,
            "accumulated_count": checkpoint.accumulated_count,
            "accumulated_root": checkpoint.accumulated_root,
            "lease_revision": checkpoint.lease_revision,
            "fence": checkpoint.fence,
            "recorded_at": checkpoint.recorded_at,
        }
        if existing is None:
            self._session.execute(
                insert(CHECKPOINTS).values(job_id=job_id, route_key=route_key, **values)
            )
        else:
            result = cast(
                CursorResult[Any],
                self._session.execute(
                    update(CHECKPOINTS)
                    .where(
                        CHECKPOINTS.c.job_id == job_id,
                        CHECKPOINTS.c.route_key == route_key,
                        CHECKPOINTS.c.lease_revision <= checkpoint.lease_revision,
                        CHECKPOINTS.c.fence <= checkpoint.fence,
                        CHECKPOINTS.c.page_number < checkpoint.page_number,
                    )
                    .values(**values)
                ),
            )
            if result.rowcount != 1:
                raise ValueError("STALE_CHECKPOINT_WRITE")

    def save_receipt(self, job_id: str, receipt: MaterializationReceipt) -> None:
        job = self._session.execute(select(JOBS).where(JOBS.c.job_id == job_id)).mappings().one()
        candidate = receipt.candidate
        receipt_id = canonical_hash("L3-M04-RECEIPT-ID-V1", (job_id, job["manifest_checksum"]))
        checksum = canonical_hash(
            "L3-M04-RECEIPT-V1",
            (
                receipt_id,
                receipt.state.value,
                candidate.required_entry_count,
                candidate.verified_entry_count,
                candidate.reference_root,
                candidate.evidence_root,
                candidate.lineage_root,
            ),
        )
        now = datetime.now(UTC)
        self._session.execute(
            insert(RECEIPTS).values(
                receipt_id=receipt_id,
                job_id=job_id,
                organization_id=job["organization_id"],
                manifest_id=job["manifest_id"],
                manifest_version=job["manifest_version"],
                manifest_checksum=job["manifest_checksum"],
                state=receipt.state.value,
                receipt_checksum=checksum,
                required_entry_count=candidate.required_entry_count,
                verified_entry_count=candidate.verified_entry_count,
                failed_entry_count=candidate.failed_entry_count,
                omissions=candidate.omissions,
                reference_root=candidate.reference_root,
                evidence_root=candidate.evidence_root,
                lineage_root=candidate.lineage_root,
                started_at=now,
                finished_at=now,
            )
        )
        if candidate.stores:
            self._session.execute(
                insert(STORE_RESULTS),
                [
                    {
                        "receipt_id": receipt_id,
                        "store_module": item.store_module,
                        "state": item.state,
                        "item_count": item.item_count,
                        "item_root": item.item_root,
                    }
                    for item in candidate.stores
                ],
            )

    def get_head(self, organization_id: str, scope_key: str) -> MaterializedHead | None:
        row = (
            self._session.execute(
                select(HEADS).where(
                    HEADS.c.organization_id == organization_id, HEADS.c.scope_key == scope_key
                )
            )
            .mappings()
            .one_or_none()
        )
        return (
            None
            if row is None
            else MaterializedHead(
                row["organization_id"],
                row["scope_key"],
                row["manifest_id"],
                row["manifest_version"],
                row["manifest_checksum"],
                row["receipt_id"],
                row["receipt_checksum"],
                row["head_token"],
            )
        )

    def compare_and_set_head(
        self, expected: MaterializedHead | None, updated: MaterializedHead
    ) -> bool:
        values = {
            "manifest_id": updated.manifest_id,
            "manifest_version": updated.manifest_version,
            "manifest_checksum": updated.manifest_checksum,
            "receipt_id": updated.receipt_id,
            "receipt_checksum": updated.receipt_checksum,
            "head_token": updated.token,
            "advanced_at": datetime.now(UTC),
        }
        if expected is None:
            if self.get_head(updated.organization_id, updated.scope_key) is not None:
                return False
            self._session.execute(
                insert(HEADS).values(
                    organization_id=updated.organization_id, scope_key=updated.scope_key, **values
                )
            )
            return True
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(HEADS)
                .where(
                    HEADS.c.organization_id == expected.organization_id,
                    HEADS.c.scope_key == expected.scope_key,
                    HEADS.c.head_token == expected.token,
                    HEADS.c.manifest_version < updated.manifest_version,
                )
                .values(**values)
            ),
        )
        return result.rowcount == 1

    def manifest_lifecycle(
        self, organization_id: str, manifest_id: str, version: int
    ) -> str | None:
        value = self._session.execute(
            select(MANIFESTS.c.lifecycle).where(
                MANIFESTS.c.organization_id == organization_id,
                MANIFESTS.c.manifest_id == manifest_id,
                MANIFESTS.c.manifest_version == version,
            )
        ).scalar_one_or_none()
        return None if value is None else str(value)

    def set_lifecycle(
        self, organization_id: str, manifest_id: str, version: int, lifecycle: str
    ) -> None:
        self._session.execute(
            update(MANIFESTS)
            .where(
                MANIFESTS.c.organization_id == organization_id,
                MANIFESTS.c.manifest_id == manifest_id,
                MANIFESTS.c.manifest_version == version,
            )
            .values(lifecycle=lifecycle)
        )

    def save_resync(self, request: ResyncCommandV1) -> str:
        existing = self._session.execute(
            select(RESYNC_REQUESTS.c.resync_id).where(
                RESYNC_REQUESTS.c.organization_id == request.organization_id,
                RESYNC_REQUESTS.c.idempotency_key == request.idempotency_key,
            )
        ).scalar_one_or_none()
        if existing:
            return str(existing)
        resync_id = canonical_hash(
            "L3-M04-RESYNC-V1", (request.organization_id, request.idempotency_key)
        )[:32]
        self._session.execute(
            insert(RESYNC_REQUESTS).values(
                resync_id=resync_id,
                organization_id=request.organization_id,
                idempotency_key=request.idempotency_key,
                principal_id=request.principal_id,
                purpose_code=request.purpose_code,
                reason_code=request.reason_code,
                mode=request.mode,
                selector={"scope_key": request.scope_key, "manifest_id": request.manifest_id},
                state="ACCEPTED",
                created_at=datetime.now(UTC),
            )
        )
        return resync_id

    def operational_counts(self, organization_id: str) -> tuple[int, int, int]:
        rows: dict[str, int] = {
            str(state): int(count)
            for state, count in self._session.execute(
                select(JOBS.c.state, func.count())
                .where(JOBS.c.organization_id == organization_id)
                .group_by(JOBS.c.state)
            ).all()
        }
        return (
            int(rows.get("PENDING", 0)),
            int(rows.get("FAILED_RETRYABLE", 0)),
            int(rows.get("FAILED_INTEGRITY", 0)),
        )

    def sync_progress(self, organization_id: str, limit: int) -> tuple[SyncJobProgressV1, ...]:
        """The most recent sync jobs with route counts per store (two bounded queries)."""
        jobs = (
            self._session.execute(
                select(
                    JOBS.c.job_id,
                    JOBS.c.manifest_id,
                    JOBS.c.manifest_version,
                    JOBS.c.state,
                    JOBS.c.phase,
                    JOBS.c.planned_entry_count,
                    JOBS.c.created_at,
                    JOBS.c.updated_at,
                    MANIFESTS.c.scope_key,
                )
                .select_from(
                    JOBS.outerjoin(
                        MANIFESTS,
                        and_(
                            MANIFESTS.c.organization_id == JOBS.c.organization_id,
                            MANIFESTS.c.manifest_id == JOBS.c.manifest_id,
                            MANIFESTS.c.manifest_version == JOBS.c.manifest_version,
                            MANIFESTS.c.manifest_checksum == JOBS.c.manifest_checksum,
                        ),
                    )
                )
                .where(JOBS.c.organization_id == organization_id)
                .order_by(JOBS.c.updated_at.desc(), JOBS.c.job_id)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        if not jobs:
            return ()
        counts: dict[str, dict[str, dict[str, int]]] = {}
        for job_id, store, state, count in self._session.execute(
            select(ROUTES.c.job_id, ROUTES.c.store_module, ROUTES.c.state, func.count())
            .where(ROUTES.c.job_id.in_([row["job_id"] for row in jobs]))
            .group_by(ROUTES.c.job_id, ROUTES.c.store_module, ROUTES.c.state)
        ).all():
            counts.setdefault(str(job_id), {}).setdefault(str(store), {})[str(state)] = int(count)
        return tuple(
            SyncJobProgressV1(
                job_id=row["job_id"],
                scope_key=row["scope_key"] or "",
                manifest_id=row["manifest_id"],
                manifest_version=row["manifest_version"],
                state=row["state"],
                phase=row["phase"],
                planned_entry_count=row["planned_entry_count"] or 0,
                stores=tuple(
                    _store_progress(store, states)
                    for store, states in sorted(counts.get(row["job_id"], {}).items())
                    if store in STORE_MODULES
                ),
                created_at=_aware(row["created_at"]),
                updated_at=_aware(row["updated_at"]),
            )
            for row in jobs
        )

    def lineage_page(
        self, organization_id: str, anchor_id: str, direction: str, limit: int, cursor: str | None
    ) -> tuple[tuple[LineageNodeV1, ...], tuple[LineageEdgeV1, ...], str | None]:
        # The typed node prefix selects the (organization, type, id) index on each side.
        node_type = lineage_node_type(anchor_id)
        outgoing: Any = LINEAGE_EDGES.c.from_id == anchor_id
        incoming: Any = LINEAGE_EDGES.c.to_id == anchor_id
        if node_type is not None:
            outgoing = and_(LINEAGE_EDGES.c.from_type == node_type, outgoing)
            incoming = and_(LINEAGE_EDGES.c.to_type == node_type, incoming)
        condition = outgoing if direction == "DOWNSTREAM" else incoming
        if direction == "BOTH":
            condition = or_(outgoing, incoming)
        if cursor is not None:
            if self._cursor_codec is None:
                raise ValueError("SIGNED_CURSOR_NOT_CONFIGURED")
            position = self._cursor_codec.decode(cursor, organization_id, "LINEAGE").position
            condition = condition & (LINEAGE_EDGES.c.edge_id > position)
        rows = (
            self._session.execute(
                select(LINEAGE_EDGES)
                .where(LINEAGE_EDGES.c.organization_id == organization_id, condition)
                .order_by(LINEAGE_EDGES.c.edge_id)
                .limit(limit + 1)
            )
            .mappings()
            .all()
        )
        page, has_more = rows[:limit], len(rows) > limit
        edges = tuple(
            LineageEdgeV1(
                edge_id=row["edge_id"],
                kind=row["edge_kind"],
                from_id=row["from_id"],
                to_id=row["to_id"],
                checksum=row["edge_checksum"],
                state=row["state"],
                required=row["required"],
                missing_reason=row["missing_reason"],
            )
            for row in page
        )
        next_cursor = None
        if has_more and page:
            if self._cursor_codec is None:
                raise ValueError("SIGNED_CURSOR_NOT_CONFIGURED")
            next_cursor = self._cursor_codec.encode(
                CursorPayload(organization_id, "LINEAGE", str(page[-1]["edge_id"]))
            )
        return read_lineage_nodes(self._session, organization_id, edges), edges, next_cursor


_PENDING_ROUTES = frozenset(state.value for state in PENDING_ROUTE_STATES)
_FAILED_ROUTES = frozenset({RouteState.FAILED_RETRYABLE.value, RouteState.FAILED_INTEGRITY.value})


def _store_progress(store: str, states: dict[str, int]) -> SyncStoreProgressV1:
    return SyncStoreProgressV1.model_validate(
        {
            "store_module": store,
            "total": sum(states.values()),
            "verified": states.get(RouteState.VERIFIED.value, 0),
            "pending": sum(count for state, count in states.items() if state in _PENDING_ROUTES),
            "failed": sum(count for state, count in states.items() if state in _FAILED_ROUTES),
        }
    )


def _aware(value: datetime) -> datetime:
    """SQLite returns naive timestamps; the catalog stores UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


__all__ = ["SqlCatalogRepository"]
