"""Bounded current/pinned read projections without cross-schema joins."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import assert_never

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_platform.layer3.curated_store.ports import ReadPage
from data_platform.layer3.curated_store.public.v1 import CuratedReadItemV1, CuratedReadRequestV1
from data_platform.layer3.curated_store.public.v1.read import (
    GetEntityQueryV1,
    ListDocumentElementsQueryV1,
    ListFactsQueryV1,
    ListMembersQueryV1,
    ListRecordsQueryV1,
    ListRelationsQueryV1,
)

from .cursors import CursorCodec, CursorPosition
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
        offset = 0
        if request.cursor:
            offset = self._cursor_codec.decode(
                request.cursor,
                organization_id=request.organization_id,
                query_fingerprint=query_fingerprint,
                visibility_fingerprint=visibility_fingerprint,
            ).offset
        rows = (
            self._session.execute(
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
                )
                .order_by(
                    CURATED_OBJECTS.c.object_kind,
                    CURATED_OBJECTS.c.object_identity,
                    CURATED_OBJECTS.c.object_version,
                )
                .limit(501)
            )
            .mappings()
            .all()
        )
        matched = [row for row in rows if _matches(row["body"], request)]
        selected = matched[offset : offset + request.limit]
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
        if offset + request.limit < len(matched):
            next_cursor = self._cursor_codec.encode(
                CursorPosition(
                    request.organization_id,
                    query_fingerprint,
                    visibility_fingerprint,
                    offset + request.limit,
                )
            )
        return ReadPage(items, next_cursor)


__all__ = ["SqlCuratedProjectionReader"]
