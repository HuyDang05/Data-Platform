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

from data_platform.layer3.curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3.curated_store.infrastructure.db.models import (
    CURATED_OBJECTS,
    MEMBERSHIPS,
)
from data_platform.layer3.curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3.curated_store.public.v1 import CuratedReadRequestV1

ORG, MANIFEST, SHA = "org-a", "manifest-1", "a" * 64
EXAMPLE = Path("specs/014-l3-m01-curated-data-store/contracts/examples/curated-write-v1.json")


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
