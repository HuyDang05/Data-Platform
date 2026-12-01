"""Set-based M01 writes for route bundles: many single-page artifacts in one transaction.

A bundle carries up to ~100 small artifacts of one M04 job (each still its own route). Doing the
per-page work of ``WriteCuratedPage`` row by row costs ~10 database round trips per artifact;
here every step is one statement for the whole bundle. Semantics are identical to the single
page path (same receipts, roots, memberships and audit rows); any conflict raises so the caller
can fall back to the exact single-route path for every route of the bundle.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from sqlalchemy import insert, literal, select, tuple_, update
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.domain.artifacts import ArtifactState
from data_platform.layer3_storage.m01_curated_store.domain.errors import IntegrityConflict
from data_platform.layer3_storage.m01_curated_store.domain.integrity import canonical_root
from data_platform.layer3_storage.m01_curated_store.domain.membership import MembershipState
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.lookup_index import (
    write_lookup_index,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    AUDIT_EVENTS,
    CURATED_OBJECTS,
    MANIFEST_BINDINGS,
    MEMBERSHIPS,
    PAGE_RECEIPTS,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
    _object_identity,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationPort
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1

_CHUNK = 500
PageKey = tuple[str, str, int, str, str, int, str]


@dataclass(frozen=True, slots=True)
class BundleWrite:
    """The outcome of one page of a bundle (mirrors the single path's result fields)."""

    status: str  # COMMITTED | UNCHANGED
    item_root: str
    accepted_count: int
    inserted_count: int
    unchanged_count: int


def _page_key(request: CuratedWriteRequestV1) -> PageKey:
    return (
        request.organization_id,
        request.manifest_id,
        request.manifest_version,
        request.group_kind,
        request.artifact_id,
        request.artifact_version,
        request.page_key,
    )


def _reference_ids(request: CuratedWriteRequestV1) -> set[str]:
    values: set[str] = set()
    for item in request.items:
        values.update(item.evidence_reference_ids)
        values.update(item.source_reference_ids)
        values.add(item.classification.binding_ref)
        for field in getattr(item, "fields", {}).values():
            values.update(field.evidence_reference_ids)
            values.add(field.classification.binding_ref)
    return values


class SqlCuratedBundleWriter:
    def __init__(self, session: Session, *, now: Callable[[], datetime] | None = None) -> None:
        self._session = session
        self._now = now or (lambda: datetime.now(UTC))

    # -- pages ----------------------------------------------------------------------------
    def write_pages(
        self, requests: Sequence[CuratedWriteRequestV1], references: ReferenceValidationPort
    ) -> dict[PageKey, BundleWrite]:
        if not requests:
            return {}
        if len({_page_key(r) for r in requests}) != len(requests):
            raise IntegrityConflict("duplicate page identity in one bundle")
        roots = {
            _page_key(r): canonical_root([item.model_dump(mode="json") for item in r.items])
            for r in requests
        }
        outcome: dict[PageKey, BundleWrite] = {}
        prior = self._existing_pages(requests)
        fresh: list[CuratedWriteRequestV1] = []
        for request in requests:
            key = _page_key(request)
            row = prior.get(key)
            if row is None:
                fresh.append(request)
                continue
            if row["page_checksum"] != request.page_checksum or row["item_root"] != roots[key]:
                raise IntegrityConflict("page identity already exists with another checksum/root")
            outcome[key] = BundleWrite(
                "UNCHANGED", row["item_root"], row["item_count"], 0, row["item_count"]
            )
        committed_at = self._now()
        audits: list[dict[str, Any]] = [
            self._audit_row(request, "UNCHANGED", 0, outcome[_page_key(request)].accepted_count)
            for request in requests
            if _page_key(request) in outcome
        ]
        if fresh:
            self._validate(fresh, references)
            outcome.update(self._commit(fresh, roots, committed_at, audits))
        elif audits:
            self._session.execute(insert(AUDIT_EVENTS), audits)
        self._session.commit()
        for request in fresh:
            SqlCuratedRepository._known_bindings.setdefault(self._session.get_bind(), set()).add(
                (request.organization_id, request.manifest_id, request.manifest_version)
            )
        return outcome

    def _existing_pages(self, requests: Sequence[CuratedWriteRequestV1]) -> dict[PageKey, Any]:
        keys = [_page_key(r) for r in requests]
        found: dict[PageKey, Any] = {}
        for start in range(0, len(keys), _CHUNK):
            rows = self._session.execute(
                select(PAGE_RECEIPTS).where(
                    tuple_(
                        PAGE_RECEIPTS.c.organization_id,
                        PAGE_RECEIPTS.c.manifest_id,
                        PAGE_RECEIPTS.c.manifest_version,
                        PAGE_RECEIPTS.c.group_kind,
                        PAGE_RECEIPTS.c.artifact_id,
                        PAGE_RECEIPTS.c.artifact_version,
                        PAGE_RECEIPTS.c.page_key,
                    ).in_(keys[start : start + _CHUNK])
                )
            ).mappings()
            for row in rows:
                found[
                    (
                        row["organization_id"],
                        row["manifest_id"],
                        row["manifest_version"],
                        row["group_kind"],
                        row["artifact_id"],
                        row["artifact_version"],
                        row["page_key"],
                    )
                ] = row
        return found

    @staticmethod
    def _validate(
        requests: Sequence[CuratedWriteRequestV1], references: ReferenceValidationPort
    ) -> None:
        by_receipt: dict[tuple[str, str, str, str], set[str]] = {}
        for request in requests:
            receipt = request.reference_validation_receipt
            key = (
                request.organization_id,
                receipt.receipt_id,
                receipt.receipt_checksum,
                receipt.reference_set_root,
            )
            by_receipt.setdefault(key, set()).update(_reference_ids(request))
        for (org, receipt_id, checksum, root), ids in by_receipt.items():
            wanted = tuple(sorted(ids))
            answer = references.validate(
                organization_id=org,
                receipt_id=receipt_id,
                receipt_checksum=checksum,
                reference_set_root=root,
                reference_ids=wanted,
            )
            if not answer.valid or set(answer.resolved_reference_ids) != set(wanted):
                raise IntegrityConflict("L3-M01-REFERENCE-GAP")

    def _commit(
        self,
        requests: Sequence[CuratedWriteRequestV1],
        roots: dict[PageKey, str],
        committed_at: datetime,
        audits: list[dict[str, Any]],
    ) -> dict[PageKey, BundleWrite]:
        org = requests[0].organization_id
        if any(r.organization_id != org for r in requests):
            raise IntegrityConflict("a bundle belongs to one organization")
        artifact_keys = sorted({(r.artifact_id, r.artifact_version) for r in requests})
        existing_artifacts = {
            (row.artifact_id, row.artifact_version): row
            for row in self._session.execute(
                select(
                    ARTIFACT_VERSIONS.c.artifact_id,
                    ARTIFACT_VERSIONS.c.artifact_version,
                    ARTIFACT_VERSIONS.c.artifact_checksum,
                    ARTIFACT_VERSIONS.c.expected_item_count,
                    ARTIFACT_VERSIONS.c.expected_root,
                    ARTIFACT_VERSIONS.c.state,
                ).where(
                    ARTIFACT_VERSIONS.c.organization_id == org,
                    tuple_(
                        ARTIFACT_VERSIONS.c.artifact_id, ARTIFACT_VERSIONS.c.artifact_version
                    ).in_(artifact_keys),
                )
            )
        }
        self._ensure_bindings(requests)
        keyed = [
            (r, (item.item_type, _object_identity(item), item.item_version), item)
            for r in requests
            for item in r.items
        ]
        object_keys = sorted({key for _, key, _ in keyed})
        objects: dict[tuple[str, str, int], str] = {}
        members: set[tuple[str, int, tuple[str, str, int]]] = set()
        for start in range(0, len(object_keys), _CHUNK):
            chunk = object_keys[start : start + _CHUNK]
            for row in self._session.execute(
                select(
                    CURATED_OBJECTS.c.object_kind,
                    CURATED_OBJECTS.c.object_identity,
                    CURATED_OBJECTS.c.object_version,
                    CURATED_OBJECTS.c.artifact_checksum,
                    MEMBERSHIPS.c.manifest_id,
                    MEMBERSHIPS.c.manifest_version,
                )
                .select_from(
                    CURATED_OBJECTS.outerjoin(
                        MEMBERSHIPS,
                        (MEMBERSHIPS.c.organization_id == CURATED_OBJECTS.c.organization_id)
                        & (MEMBERSHIPS.c.object_kind == CURATED_OBJECTS.c.object_kind)
                        & (MEMBERSHIPS.c.object_identity == CURATED_OBJECTS.c.object_identity)
                        & (MEMBERSHIPS.c.object_version == CURATED_OBJECTS.c.object_version),
                    )
                )
                .where(
                    CURATED_OBJECTS.c.organization_id == org,
                    tuple_(
                        CURATED_OBJECTS.c.object_kind,
                        CURATED_OBJECTS.c.object_identity,
                        CURATED_OBJECTS.c.object_version,
                    ).in_(chunk),
                )
            ):
                key = (row.object_kind, row.object_identity, row.object_version)
                objects[key] = row.artifact_checksum
                if row.manifest_id is not None:
                    members.add((row.manifest_id, int(row.manifest_version), key))
        new_artifacts: list[dict[str, Any]] = []
        completing: list[dict[str, Any]] = []
        seen_artifacts: set[tuple[str, int]] = set()
        for request in requests:
            akey = (request.artifact_id, request.artifact_version)
            root, count = roots[_page_key(request)], len(request.items)
            existing = existing_artifacts.get(akey)
            if existing is not None:
                if existing.artifact_checksum != request.artifact_checksum:
                    raise IntegrityConflict("artifact identity/version checksum conflict")
                if (
                    existing.state != ArtifactState.VERIFIED.value
                    and existing.expected_item_count == count
                    and existing.expected_root == root
                ):
                    completing.append(
                        {"a_id": akey[0], "a_version": akey[1], "count": count, "root": root}
                    )
                continue
            if akey in seen_artifacts:
                raise IntegrityConflict("one artifact appears twice in a bundle")
            seen_artifacts.add(akey)
            new_artifacts.append(
                {
                    "organization_id": org,
                    "artifact_id": akey[0],
                    "artifact_version": akey[1],
                    "artifact_checksum": request.artifact_checksum,
                    "group_kind": request.group_kind,
                    "producer_module": request.producer_module,
                    "contract_name": f"data-platform.{request.producer_module.lower()}",
                    "contract_version": "candidate",
                    "expected_item_count": count,
                    "expected_root": root,
                    "state": ArtifactState.VERIFIED.value,  # its expectation is this very page
                    "verified_item_count": count,
                    "verified_root": root,
                    "verified_at": committed_at,
                    "created_at": committed_at,
                }
            )
        object_rows: list[dict[str, Any]] = []
        membership_rows: list[dict[str, Any]] = []
        receipt_rows: list[dict[str, Any]] = []
        outcome: dict[PageKey, BundleWrite] = {}
        planned_objects: dict[tuple[str, str, int], str] = {}
        planned_members: set[tuple[str, int, tuple[str, str, int]]] = set()
        for request in requests:
            inserted = unchanged = 0
            for item in request.items:
                key = (item.item_type, _object_identity(item), item.item_version)
                checksum = objects.get(key, planned_objects.get(key))
                if checksum is None:
                    planned_objects[key] = request.artifact_checksum
                    inserted += 1
                    object_rows.append(
                        {
                            "organization_id": org,
                            "object_kind": key[0],
                            "object_identity": key[1],
                            "object_version": key[2],
                            "artifact_id": request.artifact_id,
                            "artifact_version": request.artifact_version,
                            "artifact_checksum": request.artifact_checksum,
                            "body": item.model_dump(mode="json"),
                        }
                    )
                elif checksum == request.artifact_checksum:
                    unchanged += 1
                else:
                    raise IntegrityConflict("curated object version checksum conflict")
                member = (request.manifest_id, request.manifest_version, key)
                if member not in members and member not in planned_members:
                    planned_members.add(member)
                    membership_rows.append(
                        {
                            "organization_id": org,
                            "manifest_id": request.manifest_id,
                            "manifest_version": request.manifest_version,
                            "object_kind": key[0],
                            "object_identity": key[1],
                            "object_version": key[2],
                            "artifact_id": request.artifact_id,
                            "artifact_version": request.artifact_version,
                            "state": MembershipState.MATERIALIZED.value,
                        }
                    )
            receipt = request.reference_validation_receipt
            root = roots[_page_key(request)]
            receipt_rows.append(
                {
                    "organization_id": org,
                    "manifest_id": request.manifest_id,
                    "manifest_version": request.manifest_version,
                    "group_kind": request.group_kind,
                    "artifact_id": request.artifact_id,
                    "artifact_version": request.artifact_version,
                    "page_key": request.page_key,
                    "page_number": request.page_number,
                    "page_checksum": request.page_checksum,
                    "item_count": len(request.items),
                    "item_root": root,
                    "inserted_count": inserted,
                    "unchanged_count": unchanged,
                    "validation_receipt_id": receipt.receipt_id,
                    "validation_receipt_checksum": receipt.receipt_checksum,
                    "idempotency_key_hash": sha256(request.idempotency_key.encode()).hexdigest(),
                    "committed_at": committed_at,
                    "correlation_id": request.correlation_id,
                }
            )
            audits.append(self._audit_row(request, "COMMITTED", inserted, unchanged))
            outcome[_page_key(request)] = BundleWrite(
                "COMMITTED", root, len(request.items), inserted, unchanged
            )
        for table, rows in (
            (ARTIFACT_VERSIONS, new_artifacts),
            (CURATED_OBJECTS, object_rows),
            (MEMBERSHIPS, membership_rows),
            (PAGE_RECEIPTS, receipt_rows),
            (AUDIT_EVENTS, audits),
        ):
            if rows:
                self._session.execute(insert(table), rows)
        write_lookup_index(self._session, requests)
        for done in completing:
            self._session.execute(
                update(ARTIFACT_VERSIONS)
                .where(
                    ARTIFACT_VERSIONS.c.organization_id == org,
                    ARTIFACT_VERSIONS.c.artifact_id == done["a_id"],
                    ARTIFACT_VERSIONS.c.artifact_version == done["a_version"],
                )
                .values(
                    state=ArtifactState.VERIFIED.value,
                    verified_item_count=done["count"],
                    verified_root=done["root"],
                    verified_at=committed_at,
                )
            )
        return outcome

    def _ensure_bindings(self, requests: Sequence[CuratedWriteRequestV1]) -> None:
        known = SqlCuratedRepository._known_bindings.setdefault(self._session.get_bind(), set())
        wanted = {
            (r.organization_id, r.manifest_id, r.manifest_version): r
            for r in requests
            if (r.organization_id, r.manifest_id, r.manifest_version) not in known
        }
        if not wanted:
            return
        present = {
            (row.organization_id, row.manifest_id, row.manifest_version)
            for row in self._session.execute(
                select(
                    MANIFEST_BINDINGS.c.organization_id,
                    MANIFEST_BINDINGS.c.manifest_id,
                    MANIFEST_BINDINGS.c.manifest_version,
                ).where(
                    tuple_(
                        MANIFEST_BINDINGS.c.organization_id,
                        MANIFEST_BINDINGS.c.manifest_id,
                        MANIFEST_BINDINGS.c.manifest_version,
                    ).in_(sorted(wanted))
                )
            )
        }
        rows = [
            {
                "organization_id": r.organization_id,
                "scope_key": r.scope_key,
                "manifest_id": r.manifest_id,
                "manifest_version": r.manifest_version,
                "manifest_checksum": r.manifest_checksum,
                "lifecycle": "PUBLISHED",
                "completeness": "COMPLETE",
                "route_reference": r.reference_validation_receipt.receipt_id,
                "registered_at": self._now(),
                "correlation_id": r.correlation_id,
            }
            for key, r in sorted(wanted.items())
            if key not in present
        ]
        if rows:
            self._session.execute(insert(MANIFEST_BINDINGS), rows)

    def _audit_row(
        self, request: CuratedWriteRequestV1, outcome: str, inserted: int, unchanged: int
    ) -> dict[str, Any]:
        return {
            "organization_id": request.organization_id,
            "event_type": "CURATED_PAGE_WRITE",
            "correlation_id": request.correlation_id,
            "outcome_code": outcome,
            "safe_metadata": {
                "manifest_id": request.manifest_id,
                "artifact_id": request.artifact_id,
                "inserted": inserted,
                "unchanged": unchanged,
            },
            "occurred_at": self._now(),
        }

    # -- carry-forward ------------------------------------------------------------------------
    def carry_forward(self, routes: Sequence[Any]) -> dict[str, tuple[tuple[int, str], ...]]:
        """``SqlCuratedRepository.carry_forward`` for a whole bundle in a few statements.

        Same rules: exact checksum, an earlier ACTIVATED manifest (memberships CURRENT or
        HISTORICAL), and nothing of the new manifest exists yet for that artifact.
        """
        if not routes:
            return {}
        org = routes[0].organization_id
        target = (routes[0].manifest_id, routes[0].manifest_version)
        if any(
            (r.organization_id, r.manifest_id, r.manifest_version) != (org, *target) for r in routes
        ):
            return {}
        wanted = {(r.artifact_id, r.artifact_version): r for r in routes}
        keys = sorted(wanted)
        verified = {
            (row.artifact_id, row.artifact_version)
            for row in self._session.execute(
                select(
                    ARTIFACT_VERSIONS.c.artifact_id,
                    ARTIFACT_VERSIONS.c.artifact_version,
                    ARTIFACT_VERSIONS.c.artifact_checksum,
                ).where(
                    ARTIFACT_VERSIONS.c.organization_id == org,
                    tuple_(
                        ARTIFACT_VERSIONS.c.artifact_id, ARTIFACT_VERSIONS.c.artifact_version
                    ).in_(keys),
                )
            )
            if row.artifact_checksum
            == wanted[(row.artifact_id, row.artifact_version)].artifact_checksum
        }
        if not verified:
            return {}
        member_rows = self._session.execute(
            select(
                MEMBERSHIPS.c.artifact_id,
                MEMBERSHIPS.c.artifact_version,
                MEMBERSHIPS.c.manifest_id,
                MEMBERSHIPS.c.manifest_version,
                MEMBERSHIPS.c.state,
            )
            .where(
                MEMBERSHIPS.c.organization_id == org,
                tuple_(MEMBERSHIPS.c.artifact_id, MEMBERSHIPS.c.artifact_version).in_(
                    sorted(verified)
                ),
            )
            .distinct()
        ).all()
        started = {
            (row.artifact_id, row.artifact_version)
            for row in member_rows
            if (row.manifest_id, row.manifest_version) == target
        }
        prior: dict[tuple[str, int], tuple[str, int]] = {}
        for row in member_rows:
            akey = (row.artifact_id, row.artifact_version)
            if akey in started or (row.manifest_id, row.manifest_version) == target:
                continue
            if row.state not in (MembershipState.CURRENT.value, MembershipState.HISTORICAL.value):
                continue
            best = prior.get(akey)
            if best is None or row.manifest_version > best[1]:
                prior[akey] = (row.manifest_id, int(row.manifest_version))
        if not prior:
            return {}
        pairs = sorted((a, v, m, mv) for (a, v), (m, mv) in prior.items())
        page_rows = (
            self._session.execute(
                select(PAGE_RECEIPTS).where(
                    PAGE_RECEIPTS.c.organization_id == org,
                    tuple_(
                        PAGE_RECEIPTS.c.artifact_id,
                        PAGE_RECEIPTS.c.artifact_version,
                        PAGE_RECEIPTS.c.manifest_id,
                        PAGE_RECEIPTS.c.manifest_version,
                    ).in_(pairs),
                )
            )
            .mappings()
            .all()
        )
        target_pages = self._session.execute(
            select(PAGE_RECEIPTS.c.artifact_id, PAGE_RECEIPTS.c.artifact_version).where(
                PAGE_RECEIPTS.c.organization_id == org,
                PAGE_RECEIPTS.c.manifest_id == target[0],
                PAGE_RECEIPTS.c.manifest_version == target[1],
                tuple_(PAGE_RECEIPTS.c.artifact_id, PAGE_RECEIPTS.c.artifact_version).in_(
                    sorted(prior)
                ),
            )
        ).all()
        blocked = {(row.artifact_id, row.artifact_version) for row in target_pages}
        pages: dict[tuple[str, int], list[Any]] = {}
        for page in page_rows:
            akey = (page["artifact_id"], page["artifact_version"])
            if akey in blocked or page["group_kind"] != wanted[akey].group_kind:
                continue
            pages.setdefault(akey, []).append(page)
        chosen = {
            akey: sorted(rows, key=lambda r: r["page_number"])
            for akey, rows in pages.items()
            if rows and all(r["page_number"] is not None for r in rows)
        }
        if not chosen:
            return {}
        self._ensure_bindings_for_routes([wanted[akey] for akey in chosen])
        chosen_pairs = sorted((a, v, *prior[(a, v)]) for (a, v) in chosen)
        self._session.execute(
            insert(MEMBERSHIPS).from_select(
                [
                    "organization_id",
                    "manifest_id",
                    "manifest_version",
                    "object_kind",
                    "object_identity",
                    "object_version",
                    "artifact_id",
                    "artifact_version",
                    "state",
                ],
                select(
                    MEMBERSHIPS.c.organization_id,
                    literal(target[0]).label("manifest_id"),
                    literal(target[1]).label("manifest_version"),
                    MEMBERSHIPS.c.object_kind,
                    MEMBERSHIPS.c.object_identity,
                    MEMBERSHIPS.c.object_version,
                    MEMBERSHIPS.c.artifact_id,
                    MEMBERSHIPS.c.artifact_version,
                    literal(MembershipState.MATERIALIZED.value).label("state"),
                ).where(
                    MEMBERSHIPS.c.organization_id == org,
                    tuple_(
                        MEMBERSHIPS.c.artifact_id,
                        MEMBERSHIPS.c.artifact_version,
                        MEMBERSHIPS.c.manifest_id,
                        MEMBERSHIPS.c.manifest_version,
                    ).in_(chosen_pairs),
                ),
            )
        )
        now = self._now()
        receipt_rows = [
            {
                **{
                    column: row[column]
                    for column in (
                        "organization_id",
                        "group_kind",
                        "artifact_id",
                        "artifact_version",
                        "page_key",
                        "page_number",
                        "page_checksum",
                        "item_count",
                        "item_root",
                        "validation_receipt_id",
                        "validation_receipt_checksum",
                    )
                },
                "manifest_id": target[0],
                "manifest_version": target[1],
                "inserted_count": 0,
                "unchanged_count": row["item_count"],
                "idempotency_key_hash": sha256(
                    wanted[(row["artifact_id"], row["artifact_version"])].route_id.encode()
                ).hexdigest(),
                "committed_at": now,
                "correlation_id": wanted[
                    (row["artifact_id"], row["artifact_version"])
                ].correlation_id,
            }
            for rows in chosen.values()
            for row in rows
        ]
        self._session.execute(insert(PAGE_RECEIPTS), receipt_rows)
        self._session.commit()
        return {
            wanted[akey].route_id: tuple((int(r["item_count"]), str(r["item_root"])) for r in rows)
            for akey, rows in chosen.items()
        }

    def _ensure_bindings_for_routes(self, routes: Sequence[Any]) -> None:
        route = routes[0]
        known = SqlCuratedRepository._known_bindings.setdefault(self._session.get_bind(), set())
        key = (route.organization_id, route.manifest_id, route.manifest_version)
        if key in known:
            return
        exists = self._session.execute(
            select(MANIFEST_BINDINGS.c.row_id).where(
                MANIFEST_BINDINGS.c.organization_id == key[0],
                MANIFEST_BINDINGS.c.manifest_id == key[1],
                MANIFEST_BINDINGS.c.manifest_version == key[2],
            )
        ).scalar_one_or_none()
        if exists is None:
            self._session.execute(
                insert(MANIFEST_BINDINGS).values(
                    organization_id=key[0],
                    scope_key=route.scope_key,
                    manifest_id=key[1],
                    manifest_version=key[2],
                    manifest_checksum=route.manifest_checksum,
                    lifecycle="PUBLISHED",
                    completeness="COMPLETE",
                    route_reference=route.reference_receipt_id,
                    registered_at=self._now(),
                    correlation_id=route.correlation_id,
                )
            )


page_key = _page_key

__all__ = ["BundleWrite", "PageKey", "SqlCuratedBundleWriter", "page_key"]
