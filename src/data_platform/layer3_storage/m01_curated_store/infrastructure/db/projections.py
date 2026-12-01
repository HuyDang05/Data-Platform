"""Bounded current/pinned read projections without cross-schema joins."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Any, assert_never, cast

from sqlalchemy import ColumnElement, literal, or_, select, tuple_
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.ports import ReadPage
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadItemV1,
    CuratedReadRequestV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.read import (
    GetEntityQueryV1,
    ListDocumentElementsQueryV1,
    ListEntityRecordsQueryV1,
    ListFactsQueryV1,
    ListMembersQueryV1,
    ListRecordsQueryV1,
    ListRelationsQueryV1,
    LookupEntityQueryV1,
)

from .cursors import CursorCodec, CursorPosition
from .lookup_index import entity_output_checksums, matching_entity_ids
from .models import CURATED_OBJECTS, CURRENT_PROJECTIONS, MEMBERSHIPS


def _fingerprint(value: object) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def _matches(body: dict[str, object], request: CuratedReadRequestV1) -> bool:
    query = request.query
    if isinstance(query, GetEntityQueryV1):
        return (
            body.get("item_type") == "CANONICAL_ENTITY" and body.get("entity_id") == query.entity_id
        )
    if isinstance(query, ListRecordsQueryV1):
        return (
            body.get("item_type") == "CURATED_RECORD"
            and body.get("collection") == query.collection
            and (query.business_key is None or body.get("business_key") == query.business_key)
            and (
                query.source_record_reference is None
                or body.get("source_record_reference") == query.source_record_reference
            )
            and (
                query.source_asset_id is None
                or body.get("source_asset_id") == query.source_asset_id
            )
        )
    if isinstance(query, ListFactsQueryV1):
        subject_ids = body.get("subject_ids", [])
        return (
            body.get("item_type") == "SEMANTIC_FACT"
            and (query.fact_key is None or body.get("fact_key") == query.fact_key)
            and (
                query.subject_id is None
                or (isinstance(subject_ids, list) and query.subject_id in subject_ids)
            )
        )
    if isinstance(query, ListDocumentElementsQueryV1):
        reading_order = body.get("reading_order", 0)
        return (
            body.get("item_type") == "DOCUMENT_ELEMENT"
            and body.get("document_id") == query.document_id
            and (
                query.source_asset_id is None
                or body.get("source_asset_id") == query.source_asset_id
            )
            and (
                query.from_reading_order is None
                or (isinstance(reading_order, int) and reading_order >= query.from_reading_order)
            )
        )
    if isinstance(query, ListMembersQueryV1):
        return body.get("item_type") == "ENTITY_MEMBER" and body.get("entity_id") == query.entity_id
    if isinstance(query, ListRelationsQueryV1):
        return (
            body.get("item_type") == "ENTITY_RELATION"
            and (
                (
                    query.direction in {"OUTBOUND", "BOTH"}
                    and body.get("subject_id") == query.entity_id
                )
                or (
                    query.direction in {"INBOUND", "BOTH"}
                    and body.get("object_id") == query.entity_id
                )
            )
            and (query.predicate is None or body.get("predicate") == query.predicate)
        )
    if isinstance(query, ListEntityRecordsQueryV1):
        # Which records belong to the entity is decided in SQL (member output checksums).
        return body.get("item_type") == "CURATED_RECORD"
    if isinstance(query, LookupEntityQueryV1):
        # Which entities match is decided in SQL (the lookup index); the guard keeps the kind.
        return body.get("item_type") == "CANONICAL_ENTITY" and (
            not query.entity_types or body.get("entity_type") in query.entity_types
        )
    assert_never(query)


#: Rows scanned per round trip while collecting one page of matches.
_SCAN_BATCH = 500

#: The stored ``object_kind`` each query reads (it equals the body's ``item_type``).
_QUERY_OBJECT_KIND = {
    "GET_ENTITY": "CANONICAL_ENTITY",
    "LIST_RECORDS": "CURATED_RECORD",
    "LIST_FACTS": "SEMANTIC_FACT",
    "LIST_DOCUMENT_ELEMENTS": "DOCUMENT_ELEMENT",
    "LIST_MEMBERS": "ENTITY_MEMBER",
    "LIST_RELATIONS": "ENTITY_RELATION",
    "LOOKUP_ENTITY": "CANONICAL_ENTITY",
    "LIST_ENTITY_RECORDS": "CURATED_RECORD",
}


def _body_text(field: str) -> ColumnElement[str]:
    return cast(ColumnElement[str], CURATED_OBJECTS.c.body[field].as_string())


def _optional_equal(field: str, value: str | None) -> list[ColumnElement[bool]]:
    return [] if value is None else [_body_text(field) == value]


def _pushdown(request: CuratedReadRequestV1) -> list[ColumnElement[bool]]:
    """Exact-equality filters evaluated in SQL; ``_matches`` stays the final guard."""
    query = request.query
    if isinstance(query, GetEntityQueryV1 | ListMembersQueryV1):
        return [_body_text("entity_id") == query.entity_id]
    if isinstance(query, ListRecordsQueryV1):
        # Every optional narrowing key is pushed down too: evaluated only in ``_matches``, a
        # selective key (one record of a 3 000-record collection) forced the reader to page
        # through the whole collection in Python (~40 s on the Mongo scope).
        return [
            _body_text("collection") == query.collection,
            *_optional_equal("business_key", query.business_key),
            *_optional_equal("source_record_reference", query.source_record_reference),
            *_optional_equal("source_asset_id", query.source_asset_id),
        ]
    if isinstance(query, ListFactsQueryV1):
        return [] if query.fact_key is None else [_body_text("fact_key") == query.fact_key]
    if isinstance(query, ListDocumentElementsQueryV1):
        return [
            _body_text("document_id") == query.document_id,
            *_optional_equal("source_asset_id", query.source_asset_id),
        ]
    if isinstance(query, ListRelationsQueryV1):
        sides = []
        if query.direction in {"OUTBOUND", "BOTH"}:
            sides.append(_body_text("subject_id") == query.entity_id)
        if query.direction in {"INBOUND", "BOTH"}:
            sides.append(_body_text("object_id") == query.entity_id)
        return [or_(*sides)]
    if isinstance(query, ListEntityRecordsQueryV1):
        return [
            _body_text("item_checksum").in_(
                entity_output_checksums(request.organization_id, query.entity_id)
            )
        ]
    if isinstance(query, LookupEntityQueryV1):
        return [
            _body_text("entity_id").in_(
                matching_entity_ids(request.organization_id, query).scalar_subquery()
            )
        ]
    assert_never(query)


class SqlCuratedProjectionReader:
    def __init__(self, session: Session, cursor_codec: CursorCodec) -> None:
        self._session = session
        self._cursor_codec = cursor_codec

    def read(self, request: CuratedReadRequestV1) -> ReadPage:
        visibility = request.visibility
        if visibility.mode == "CURRENT":
            projection = (
                self._session.execute(
                    select(CURRENT_PROJECTIONS).where(
                        CURRENT_PROJECTIONS.c.organization_id == request.organization_id,
                        CURRENT_PROJECTIONS.c.scope_key == visibility.scope_key,
                    )
                )
                .mappings()
                .one_or_none()
            )
            if projection is None or (
                projection["manifest_id"],
                projection["manifest_version"],
                projection["manifest_checksum"],
                projection["projection_version"],
            ) != (
                visibility.manifest_id,
                visibility.manifest_version,
                visibility.manifest_checksum,
                visibility.projection_version,
            ):
                raise ValueError("L3-M01-VISIBILITY-MISMATCH")
            allowed_states: tuple[str, ...] = ("CURRENT",)
        else:
            allowed_states = ("MATERIALIZED", "CURRENT", "HISTORICAL")

        query_fingerprint = _fingerprint(request.query.model_dump(mode="json"))
        visibility_fingerprint = _fingerprint(visibility.model_dump(mode="json"))
        after: tuple[str, int] | None = None
        if request.cursor:
            position = self._cursor_codec.decode(
                request.cursor,
                organization_id=request.organization_id,
                query_fingerprint=query_fingerprint,
                visibility_fingerprint=visibility_fingerprint,
            )
            after = (position.after_identity, position.after_version)
        # Keyset scan of one object kind in (identity, version) order, which is unique within a
        # manifest version and served by ``uq_m01_curated_object_identity``: every batch and
        # every page starts strictly after the last key seen, so depth never adds cost and pages
        # stay exact however many objects of other kinds (or non-matching rows) exist.
        key = tuple_(CURATED_OBJECTS.c.object_identity, CURATED_OBJECTS.c.object_version)
        scan = (
            select(CURATED_OBJECTS, MEMBERSHIPS)
            .join(
                MEMBERSHIPS,
                (MEMBERSHIPS.c.organization_id == CURATED_OBJECTS.c.organization_id)
                & (MEMBERSHIPS.c.object_kind == CURATED_OBJECTS.c.object_kind)
                & (MEMBERSHIPS.c.object_identity == CURATED_OBJECTS.c.object_identity)
                & (MEMBERSHIPS.c.object_version == CURATED_OBJECTS.c.object_version),
            )
            .where(
                CURATED_OBJECTS.c.organization_id == request.organization_id,
                MEMBERSHIPS.c.manifest_id == visibility.manifest_id,
                MEMBERSHIPS.c.manifest_version == visibility.manifest_version,
                MEMBERSHIPS.c.state.in_(allowed_states),
                MEMBERSHIPS.c.object_kind == _QUERY_OBJECT_KIND[request.query.query_kind],
                *_pushdown(request),
            )
            .order_by(
                CURATED_OBJECTS.c.object_kind,
                CURATED_OBJECTS.c.object_identity,
                CURATED_OBJECTS.c.object_version,
            )
        )
        selected: list[Any] = []
        more = False
        scanned_after = after
        while not more:
            page = (
                scan
                if scanned_after is None
                else scan.where(key > tuple_(literal(scanned_after[0]), literal(scanned_after[1])))
            )
            batch = self._session.execute(page.limit(_SCAN_BATCH)).mappings().all()
            for row in batch:
                if not _matches(row["body"], request):
                    continue
                if len(selected) == request.limit:
                    more = True  # another match exists past this page
                    break
                selected.append(row)
            if more or len(batch) < _SCAN_BATCH:
                break
            scanned_after = (str(batch[-1]["object_identity"]), int(batch[-1]["object_version"]))
        items = tuple(
            CuratedReadItemV1.model_validate(
                {
                    "body": row["body"],
                    "membership": {
                        "scope_key": visibility.scope_key,
                        "manifest_id": visibility.manifest_id,
                        "manifest_version": visibility.manifest_version,
                        "manifest_checksum": visibility.manifest_checksum,
                        "state": "CURRENT" if row["state"] == "CURRENT" else "HISTORICAL",
                    },
                    "artifact_id": row["artifact_id"],
                    "artifact_version": row["artifact_version"],
                    "artifact_checksum": row["artifact_checksum"],
                }
            )
            for row in selected
        )
        next_cursor = None
        if more:
            last = selected[-1]
            next_cursor = self._cursor_codec.encode(
                CursorPosition(
                    request.organization_id,
                    query_fingerprint,
                    visibility_fingerprint,
                    str(last["object_identity"]),
                    int(last["object_version"]),
                )
            )
        return ReadPage(items, next_cursor)


__all__ = ["SqlCuratedProjectionReader"]
