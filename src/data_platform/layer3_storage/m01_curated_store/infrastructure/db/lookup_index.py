"""Write and query the entity lookup index (record lookup keys and member output refs).

Both tables are pure functions of immutable inputs (a record version's fields, a member's exact
M04 output), so every write is an idempotent insert-or-ignore: replays, carry-forward and the
one-off backfill converge on the same rows.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from data_platform.layer3_storage.m01_curated_store.domain.lookup_keys import (
    identifying_pairs,
    normalize_key,
    record_keys,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1
from data_platform.layer3_storage.m01_curated_store.public.v1.read import LookupEntityQueryV1

from .models import MEMBER_OUTPUT_REFS, RECORD_LOOKUP_KEYS

_CHUNK = 1000


def record_key_rows(organization_id: str, checksum: str, fields: Any) -> list[dict[str, Any]]:
    return [
        {
            "organization_id": organization_id,
            "output_checksum": checksum,
            "field_path": path,
            "key_kind": kind,
            "key_value": key,
        }
        for path, kind, key in record_keys(fields if isinstance(fields, dict) else {})
    ]


def request_rows(
    requests: Sequence[CuratedWriteRequestV1],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(record key rows, member output rows) for a set of write requests."""
    keys: list[dict[str, Any]] = []
    refs: list[dict[str, Any]] = []
    for request in requests:
        for item in request.items:
            if item.item_type == "CURATED_RECORD":
                fields = {
                    path: state.model_dump(mode="json") for path, state in item.fields.items()
                }
                keys.extend(record_key_rows(request.organization_id, item.item_checksum, fields))
        refs.extend(
            {
                "organization_id": request.organization_id,
                "member_version_id": ref.member_version_id,
                "entity_id": ref.entity_id,
                "entity_type": ref.entity_type,
                "output_checksum": ref.output_checksum,
            }
            for ref in request.member_output_refs
        )
    return keys, refs


def insert_ignore(session: Session, table: Any, rows: Iterable[dict[str, Any]]) -> None:
    unique = {tuple(sorted(row.items())): row for row in rows}
    values = list(unique.values())
    if not values:
        return
    dialect = session.get_bind().dialect.name
    module: Any = postgresql if dialect == "postgresql" else sqlite
    for start in range(0, len(values), _CHUNK):
        session.execute(
            module.insert(table).on_conflict_do_nothing(), values[start : start + _CHUNK]
        )


def write_lookup_index(session: Session, requests: Sequence[CuratedWriteRequestV1]) -> None:
    keys, refs = request_rows(requests)
    insert_ignore(session, RECORD_LOOKUP_KEYS, keys)
    insert_ignore(session, MEMBER_OUTPUT_REFS, refs)


def matching_entity_ids(organization_id: str, query: LookupEntityQueryV1) -> Select[Any]:
    """Entity ids whose identifying record fields match the query key (not yet visibility-bound)."""
    key = normalize_key(query.key_kind, query.value)
    value: ColumnElement[bool] = (
        RECORD_LOOKUP_KEYS.c.key_value.startswith(key, autoescape=True)
        if query.match == "PREFIX"
        else RECORD_LOOKUP_KEYS.c.key_value == key
    )
    pairs = identifying_pairs(query.entity_types)
    return (
        select(MEMBER_OUTPUT_REFS.c.entity_id)
        .join(
            RECORD_LOOKUP_KEYS,
            and_(
                RECORD_LOOKUP_KEYS.c.organization_id == MEMBER_OUTPUT_REFS.c.organization_id,
                RECORD_LOOKUP_KEYS.c.output_checksum == MEMBER_OUTPUT_REFS.c.output_checksum,
            ),
        )
        .where(
            MEMBER_OUTPUT_REFS.c.organization_id == organization_id,
            RECORD_LOOKUP_KEYS.c.key_kind == query.key_kind,
            value,
            or_(
                *(
                    and_(
                        MEMBER_OUTPUT_REFS.c.entity_type == entity_type,
                        RECORD_LOOKUP_KEYS.c.field_path == path,
                    )
                    for entity_type, path in pairs
                )
            ),
        )
        .distinct()
    )


def entity_output_checksums(organization_id: str, entity_id: str) -> Select[Any]:
    """The M04 output checksums of every member slice of one entity."""
    return (
        select(MEMBER_OUTPUT_REFS.c.output_checksum)
        .where(
            MEMBER_OUTPUT_REFS.c.organization_id == organization_id,
            MEMBER_OUTPUT_REFS.c.entity_id == entity_id,
        )
        .distinct()
    )


__all__ = [
    "entity_output_checksums",
    "insert_ignore",
    "matching_entity_ids",
    "record_key_rows",
    "request_rows",
    "write_lookup_index",
]
