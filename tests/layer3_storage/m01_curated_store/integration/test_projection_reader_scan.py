"""L3-M01 reads stay exact when a manifest holds more than one scan of other objects.

Regression: the reader once fetched the first 501 objects of the WHOLE manifest (ordered by
kind) and filtered in Python, so with >500 CANONICAL_ENTITY objects every LIST_FACTS /
LIST_RECORDS / LIST_DOCUMENT_ELEMENTS read on real data came back empty.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import insert
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    CURATED_OBJECTS,
    MEMBERSHIPS,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedReadRequestV1

ORG, MANIFEST, SHA = "org-a", "manifest-1", "a" * 64
EXAMPLE = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")


def _object(kind: str, identity: str, body: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    common = {
        "organization_id": ORG,
        "object_kind": kind,
        "object_identity": identity,
        "object_version": 1,
        "artifact_id": f"artifact-{identity}",
        "artifact_version": 1,
    }
    return (
        {**common, "artifact_checksum": SHA, "body": body},
        {**common, "manifest_id": MANIFEST, "manifest_version": 1, "state": "MATERIALIZED"},
    )


def _request(query: dict[str, Any], limit: int, cursor: str | None = None) -> CuratedReadRequestV1:
    return CuratedReadRequestV1.model_validate(
        {
            "organization_id": ORG,
            "correlation_id": "c",
            "limit": limit,
            "cursor": cursor,
            "authorization": {
                "principal_id": "p",
                "roles": ["curated-auditor"],
                "data_scopes": ["scope-a"],
                "purpose_code": "AUDIT",
                "policy_version": "v1",
            },
            "visibility": {
                "mode": "PINNED_MANIFEST",
                "scope_key": "scope-a",
                "manifest_id": MANIFEST,
                "manifest_version": 1,
                "manifest_checksum": SHA,
                "historical_access_reason": "test",
            },
            "query": query,
        }
    )


@pytest.mark.integration
def test_reads_page_exactly_past_a_full_scan_of_other_object_kinds(
    sqlite_session: Session,
) -> None:
    record = json.loads(EXAMPLE.read_text())["valid"]["items"][0]
    rows = [
        _object(
            "CANONICAL_ENTITY",
            f"entity-{i:04}",
            {"item_type": "CANONICAL_ENTITY", "entity_id": f"entity-{i:04}"},
        )
        for i in range(1200)
    ]
    for i in range(7):
        rows.append(
            _object(
                "CURATED_RECORD",
                f"customers-{i}",
                {**record, "row_key": f"customer:{i}", "business_key": f"C{i}"},
            )
        )
    for i in range(3):
        rows.append(
            _object(
                "CURATED_RECORD",
                f"orders-{i}",
                {**record, "row_key": f"order:{i}", "collection": "orders"},
            )
        )
    sqlite_session.execute(insert(CURATED_OBJECTS), [obj for obj, _ in rows])
    sqlite_session.execute(insert(MEMBERSHIPS), [member for _, member in rows])
    reader = SqlCuratedProjectionReader(sqlite_session, CursorCodec(b"k" * 32))

    query = {"query_kind": "LIST_RECORDS", "collection": "customers"}
    seen: list[str] = []
    cursor, pages = None, 0
    while True:
        page = reader.read(_request(query, 3, cursor))
        seen += [item.body.row_key for item in page.items]  # type: ignore[union-attr]
        pages += 1
        cursor = page.next_cursor
        if cursor is None:
            break
    assert pages == 3 and sorted(seen) == [f"customer:{i}" for i in range(7)]
    assert reader.read(_request({"query_kind": "LIST_FACTS"}, 50)).items == ()
    exact = reader.read(_request({"query_kind": "LIST_RECORDS", "collection": "orders"}, 3))
    assert len(exact.items) == 3 and exact.next_cursor is None


@pytest.mark.integration
def test_keyset_pages_are_exact_deep_into_a_large_collection(sqlite_session: Session) -> None:
    """Deep pages cost the same as the first: no OFFSET, every row exactly once, in key order,
    across scan batches and across object versions of the same identity."""
    from sqlalchemy import event

    record = json.loads(EXAMPLE.read_text())["valid"]["items"][0]
    rows = []
    for i in range(1300):
        obj, member = _object("CURATED_RECORD", f"rec-{i:05}", {**record, "row_key": f"r:{i}:v1"})
        rows.append((obj, member))
        if i % 10 == 0:  # a second version of the same identity in the same manifest
            rows.append(
                (
                    {**obj, "object_version": 2, "body": {**record, "row_key": f"r:{i}:v2"}},
                    {**member, "object_version": 2},
                )
            )
    rows += [
        _object("CANONICAL_ENTITY", f"e-{i}", {"item_type": "CANONICAL_ENTITY"}) for i in range(50)
    ]
    sqlite_session.execute(insert(CURATED_OBJECTS), [obj for obj, _ in rows])
    sqlite_session.execute(insert(MEMBERSHIPS), [member for _, member in rows])
    reader = SqlCuratedProjectionReader(sqlite_session, CursorCodec(b"k" * 32))
    statements: list[tuple[str, Any]] = []
    engine = sqlite_session.get_bind()
    listener = lambda *args: statements.append((str(args[2]).upper(), args[3]))  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        for limit in (500, 137):
            keys: list[str] = []
            cursor = None
            while True:
                page = reader.read(
                    _request(
                        {"query_kind": "LIST_RECORDS", "collection": "customers"}, limit, cursor
                    )
                )
                keys += [item.body.row_key for item in page.items]  # type: ignore[union-attr]
                cursor = page.next_cursor
                if cursor is None:
                    break
            expected = [
                f"r:{i}:v{v}" for i in range(1300) for v in ((1, 2) if i % 10 == 0 else (1,))
            ]
            assert keys == expected  # complete, no duplicates, (identity, version) order
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    # SQLite always renders "LIMIT ? OFFSET ?": the offset it binds must stay 0 at any depth.
    scans = [params for sql, params in statements if "FROM MAIN.M01_CURATED_OBJECTS" in sql]
    assert len(scans) > 10 and all(tuple(params)[-1] == 0 for params in scans)


@pytest.mark.integration
def test_a_legacy_offset_cursor_is_rejected(sqlite_session: Session) -> None:
    import base64
    import hashlib
    import hmac

    from data_platform.layer3_storage.m01_curated_store.infrastructure.db.projections import (
        _fingerprint,
    )

    request = _request({"query_kind": "LIST_FACTS"}, 10)
    body = json.dumps(
        {
            "organization_id": ORG,
            "query": _fingerprint(request.query.model_dump(mode="json")),
            "visibility": _fingerprint(request.visibility.model_dump(mode="json")),
            "offset": 500,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    signed = body + hmac.new(b"k" * 32, body, hashlib.sha256).digest()
    legacy = base64.urlsafe_b64encode(signed).decode().rstrip("=")
    reader = SqlCuratedProjectionReader(sqlite_session, CursorCodec(b"k" * 32))
    with pytest.raises(ValueError, match="L3-M01-CURSOR-INVALID"):
        reader.read(_request({"query_kind": "LIST_FACTS"}, 10, legacy))
