"""M04 catalog authority consumed by the M01/M02/M03 store adapters.

Every call runs in its own short transaction when built from a session factory. References are
validated against the job's REFERENCE receipt (issued when planning ends), never against the
completion receipt, which only exists after every store has verified its routes.
"""

import threading
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from ..domain.manifests import canonical_hash
from ..domain.membership import MaterializedHead
from ..domain.routing import RouteState
from .db.coordination import insert_ignore
from .db.models import (
    CHECKPOINTS,
    EVIDENCE,
    HEADS,
    JOB_REFERENCES,
    JOBS,
    MANIFESTS,
    RECEIPTS,
    REFERENCE_RECEIPTS,
    ROUTES,
)

_CHUNK = 1000
_REFERENCE_KINDS = ("EVIDENCE", "SOURCE", "CLASSIFICATION")
_MEMO_RECEIPTS = 8
_MEMO_IDS_PER_RECEIPT = 200_000


class CatalogAuthorityClient:
    def __init__(
        self,
        sessions: Callable[[], Session] | Session,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._source = sessions
        self._clock = clock or (lambda: datetime.now(UTC))
        # References this process registered (committed) per ISSUED receipt. A page writer
        # validates exactly the references its route registered a moment before, so that
        # answer is known without another round trip; anything else still asks the database.
        self._registered: OrderedDict[tuple[str, str, str], tuple[str, set[str]]] = OrderedDict()
        self._memo_lock = threading.Lock()

    def _remember(self, key: tuple[str, str, str], root: str, ids: set[str]) -> None:
        with self._memo_lock:
            entry = self._registered.get(key)
            if entry is None or entry[0] != root:
                entry = (root, set())
            entry[1].update(ids)
            if len(entry[1]) > _MEMO_IDS_PER_RECEIPT:
                self._registered.pop(key, None)
                return
            self._registered[key] = entry
            self._registered.move_to_end(key)
            while len(self._registered) > _MEMO_RECEIPTS:
                self._registered.popitem(last=False)

    def _known(self, key: tuple[str, str, str], root: str, wanted: set[str]) -> bool:
        with self._memo_lock:
            entry = self._registered.get(key)
            return entry is not None and entry[0] == root and wanted <= entry[1]

    @contextmanager
    def _tx(self) -> Iterator[Session]:
        if isinstance(self._source, Session):  # caller owns the transaction
            yield self._source
            return
        session = self._source()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def _reference_receipt(
        session: Session, organization_id: str, receipt_id: str, receipt_checksum: str
    ) -> Any:
        return (
            session.execute(
                select(REFERENCE_RECEIPTS).where(
                    REFERENCE_RECEIPTS.c.organization_id == organization_id,
                    REFERENCE_RECEIPTS.c.receipt_id == receipt_id,
                    REFERENCE_RECEIPTS.c.receipt_checksum == receipt_checksum,
                    REFERENCE_RECEIPTS.c.state == "ISSUED",
                )
            )
            .mappings()
            .one_or_none()
        )

    def validate_references(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> dict[str, Any]:
        def answer(resolved: tuple[str, ...], code: str | None) -> dict[str, Any]:
            return {
                "organization_id": organization_id,
                "receipt_id": receipt_id,
                "receipt_checksum": receipt_checksum,
                "resolved_reference_ids": resolved,
                "valid": code is None,
                "safe_code": code,
            }

        memo_key = (organization_id, receipt_id, receipt_checksum)
        if self._known(memo_key, reference_set_root, set(reference_ids)):
            return answer(tuple(sorted(set(reference_ids))), None)
        with self._tx() as session:
            receipt = self._reference_receipt(
                session, organization_id, receipt_id, receipt_checksum
            )
            if receipt is None:
                return answer((), "REFERENCE_RECEIPT_NOT_FOUND")
            if receipt["reference_root"] != reference_set_root:
                return answer((), "REFERENCE_ROOT_MISMATCH")
            wanted = sorted(set(reference_ids))
            resolved: set[str] = set()
            for start in range(0, len(wanted), _CHUNK):
                resolved.update(
                    session.execute(
                        select(JOB_REFERENCES.c.reference_id).where(
                            JOB_REFERENCES.c.job_id == receipt["job_id"],
                            JOB_REFERENCES.c.reference_id.in_(wanted[start : start + _CHUNK]),
                        )
                    ).scalars()
                )
        ordered = tuple(sorted(resolved))
        return answer(ordered, None if resolved == set(wanted) else "REFERENCE_NOT_REGISTERED")

    def register_evidence(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        evidence_ids: tuple[str, ...],
        kind: str = "EVIDENCE",
    ) -> int:
        """Add references discovered while building pages to the job's reference set.

        The receipt root stays the declared root; late references are ``declared=False``.
        ``kind`` labels them (EVIDENCE, SOURCE, CLASSIFICATION); only evidence gets a pointer.
        """
        if kind not in _REFERENCE_KINDS:
            raise ValueError("INVALID_REFERENCE_KIND")
        return self.register_references(
            organization_id=organization_id,
            receipt_id=receipt_id,
            receipt_checksum=receipt_checksum,
            references={kind: evidence_ids},
        )

    def register_references(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        references: Mapping[str, tuple[str, ...]],
    ) -> int:
        """``register_evidence`` for several reference kinds in ONE transaction."""
        if any(kind not in _REFERENCE_KINDS for kind in references):
            raise ValueError("INVALID_REFERENCE_KIND")
        if any(not value or len(value) > 512 for ids in references.values() for value in ids):
            raise ValueError("INVALID_EVIDENCE_ID")
        wanted = {kind: sorted(set(ids)) for kind, ids in references.items() if ids}
        if not wanted:
            return 0
        now = self._clock()
        with self._tx() as session:
            receipt = self._reference_receipt(
                session, organization_id, receipt_id, receipt_checksum
            )
            if receipt is None:
                raise LookupError("REFERENCE_RECEIPT_NOT_FOUND")
            evidence = wanted.get("EVIDENCE", [])
            insert_ignore(
                session,
                EVIDENCE,
                [
                    {
                        "organization_id": organization_id,
                        "evidence_id": value,
                        "evidence_version": 1,
                        "evidence_checksum": canonical_hash(
                            "L3-M04-EVIDENCE-POINTER-V1", (organization_id, value)
                        ),
                        "evidence_kind": "LAYER2_EVIDENCE",
                        "support_role": "SUPPORTS",
                        "catalog_object_id": None,
                        "source_reference_id": None,
                        "locator": {},
                        "state": "REFERENCED",
                        "missing_codes": [],
                    }
                    for value in evidence
                ],
            )
            # One reference id may be registered under several kinds; the first kind wins
            # exactly as the per-kind calls did (insert-ignore on the job reference key).
            insert_ignore(
                session,
                JOB_REFERENCES,
                [
                    {
                        "job_id": receipt["job_id"],
                        "reference_id": value,
                        "organization_id": organization_id,
                        "reference_kind": kind,
                        "declared": False,
                        "registered_at": now,
                    }
                    for kind in _REFERENCE_KINDS
                    for value in wanted.get(kind, ())
                ],
            )
        self._remember(
            (organization_id, receipt_id, receipt_checksum),
            str(receipt["reference_root"]),
            {value for ids in wanted.values() for value in ids},
        )
        return sum(len(ids) for ids in wanted.values())

    def read_reference_receipt(self, *, organization_id: str, job_id: str) -> dict[str, Any] | None:
        with self._tx() as session:
            row = (
                session.execute(
                    select(REFERENCE_RECEIPTS).where(
                        REFERENCE_RECEIPTS.c.organization_id == organization_id,
                        REFERENCE_RECEIPTS.c.job_id == job_id,
                    )
                )
                .mappings()
                .one_or_none()
            )
            return None if row is None else dict(row)

    def read_checkpoint(self, *, route_id: str, organization_id: str) -> dict[str, Any] | None:
        with self._tx() as session:
            row = (
                session.execute(
                    select(CHECKPOINTS)
                    .join(ROUTES, ROUTES.c.route_key == CHECKPOINTS.c.route_key)
                    .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
                    .where(
                        ROUTES.c.route_key == route_id, JOBS.c.organization_id == organization_id
                    )
                )
                .mappings()
                .one_or_none()
            )
        if row is None:
            return None
        return {
            "organization_id": organization_id,
            "route_id": route_id,
            "last_committed_page": row["page_number"],
            "last_item_root": row["accumulated_root"],
            "accumulated_count": row["accumulated_count"],
        }

    def acknowledge_page(
        self,
        *,
        route_id: str,
        organization_id: str,
        page_number: int,
        item_root: str,
        item_count: int = 0,
    ) -> None:
        if page_number < 1 or item_count < 0:
            raise ValueError("INVALID_PAGE_ACKNOWLEDGMENT")
        now = self._clock()
        with self._tx() as session:
            route = (
                session.execute(
                    select(ROUTES.c.job_id, ROUTES.c.attempt)
                    .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
                    .where(
                        ROUTES.c.route_key == route_id, JOBS.c.organization_id == organization_id
                    )
                )
                .mappings()
                .one_or_none()
            )
            if route is None:
                raise LookupError("L3_M04_ROUTE_NOT_FOUND")
            job_id, attempt = route["job_id"], int(route["attempt"] or 0)
            existing = (
                session.execute(
                    select(CHECKPOINTS.c.page_number, CHECKPOINTS.c.accumulated_count).where(
                        CHECKPOINTS.c.job_id == job_id, CHECKPOINTS.c.route_key == route_id
                    )
                )
                .mappings()
                .one_or_none()
            )
            if existing is None:
                session.execute(
                    insert(CHECKPOINTS).values(
                        job_id=job_id,
                        route_key=route_id,
                        page_number=page_number,
                        page_checksum=item_root,
                        accumulated_count=item_count,
                        accumulated_root=item_root,
                        lease_revision=attempt,
                        fence=attempt,
                        recorded_at=now,
                    )
                )
            elif page_number > int(existing["page_number"]):
                session.execute(
                    update(CHECKPOINTS)
                    .where(
                        CHECKPOINTS.c.job_id == job_id,
                        CHECKPOINTS.c.route_key == route_id,
                        CHECKPOINTS.c.page_number == existing["page_number"],
                    )
                    .values(
                        page_number=page_number,
                        page_checksum=item_root,
                        accumulated_count=int(existing["accumulated_count"]) + item_count,
                        accumulated_root=item_root,
                        lease_revision=attempt,
                        fence=attempt,
                        recorded_at=now,
                    )
                )
            # A replayed (equal or older) page is a no-op: stores commit before they ack.
            session.execute(
                update(ROUTES)
                .where(
                    ROUTES.c.route_key == route_id,
                    ROUTES.c.state.in_((RouteState.QUEUED.value, RouteState.DISPATCHED.value)),
                )
                .values(updated_at=now)  # progress heartbeat keeps the route from timing out
            )

    def read_receipt(self, *, organization_id: str, receipt_id: str) -> dict[str, Any] | None:
        with self._tx() as session:
            row = (
                session.execute(
                    select(RECEIPTS).where(
                        RECEIPTS.c.organization_id == organization_id,
                        RECEIPTS.c.receipt_id == receipt_id,
                    )
                )
                .mappings()
                .one_or_none()
            )
            return None if row is None else dict(row)

    def current_token(self, organization_id: str, scope_key: str) -> str:
        with self._tx() as session:
            row = session.execute(
                select(HEADS.c.head_token, MANIFESTS.c.lifecycle)
                .join(
                    MANIFESTS,
                    (MANIFESTS.c.organization_id == HEADS.c.organization_id)
                    & (MANIFESTS.c.manifest_id == HEADS.c.manifest_id)
                    & (MANIFESTS.c.manifest_version == HEADS.c.manifest_version),
                )
                .where(HEADS.c.organization_id == organization_id, HEADS.c.scope_key == scope_key)
            ).one_or_none()
        if row is None:
            raise RuntimeError("L3_M04_HEAD_NOT_READY")
        if row.lifecycle == "REVOKED":
            raise RuntimeError("L3_M04_HEAD_REVOKED")
        return str(row.head_token)

    def current_manifest_checksum(self, organization_id: str, scope_key: str) -> str:
        """The current head's manifest checksum: the store-side CURRENT read token."""
        token = self.current_token(organization_id, scope_key)
        return MaterializedHead.parse_token(token).manifest_checksum


__all__ = ["CatalogAuthorityClient"]
