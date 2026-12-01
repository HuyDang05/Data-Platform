"""LOOKUP_ENTITY: names, codes, e-mail and phone resolve to entities visible in the manifest."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.commands.apply_visibility import (
    ApplyVisibility,
)
from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.domain.lookup_keys import fold_name, hash_phone
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    MEMBER_OUTPUT_REFS,
    RECORD_LOOKUP_KEYS,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedVisibilityCommandV1,
    CuratedWriteRequestV1,
)

pytestmark = pytest.mark.integration
ORG, SCOPE, MANIFEST = "org-demo", "scope-1", "manifest-1"
MANIFEST_SHA = "a" * 64
CLASS = {"level": "INTERNAL", "binding_ref": "class-1"}
ANNA, ANH, ORDER = "ent_" + "1" * 32, "ent_" + "2" * 32, "ent_" + "3" * 32


def _sha(label: str) -> str:
    return sha256(label.encode()).hexdigest()


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


def _field(value: str) -> dict[str, Any]:
    return {
        "state": "VALID",
        "value": {"kind": "TEXT", "value": value},
        "classification": CLASS,
        "evidence_reference_ids": ["evidence-1"],
        "field_checksum": _sha(value),
    }


def _record(key: str, **fields: str) -> dict[str, Any]:
    return {
        "item_type": "CURATED_RECORD",
        "row_key": key,
        "item_version": 1,
        "item_checksum": _sha(f"output:{key}"),
        "classification": CLASS,
        "evidence_reference_ids": ["evidence-1"],
        "source_reference_ids": ["source-1"],
        "collection": "customers",
        "source_record_reference": key,
        "fields": {f"/{name}": _field(value) for name, value in fields.items()},
    }


def _entity(entity_id: str, entity_type: str) -> dict[str, Any]:
    return {
        "item_type": "CANONICAL_ENTITY",
        "row_key": f"entity:{entity_id}",
        "item_version": 1,
        "item_checksum": _sha(entity_id),
        "classification": CLASS,
        "evidence_reference_ids": ["evidence-1"],
        "source_reference_ids": ["source-1"],
        "entity_id": entity_id,
        "entity_type": entity_type,
        "entity_version": 1,
        "snapshot_checksum": _sha(f"snapshot:{entity_id}"),
    }


def _member(entity_id: str, record: str) -> dict[str, Any]:
    return {
        "item_type": "ENTITY_MEMBER",
        "row_key": f"member:{entity_id}:{record}",
        "item_version": 1,
        "item_checksum": _sha(f"member:{entity_id}:{record}"),
        "classification": CLASS,
        "evidence_reference_ids": ["evidence-1"],
        "source_reference_ids": ["source-1"],
        "entity_id": entity_id,
        "member_id": _sha(f"logical:{entity_id}:{record}"),
        "member_version_id": _sha(f"version:{entity_id}:{record}"),
        "normalized_output_reference": f"slice:{record}",
        "decision_id": "decision-1",
        "membership_state": "ACTIVE",
        "confidence_bp": 10_000,
    }


def _page(
    page: str, group: str, producer: str, items: list[dict[str, Any]], refs: list[Any] = ()
) -> CuratedWriteRequestV1:
    return CuratedWriteRequestV1.model_validate(
        {
            "organization_id": ORG,
            "correlation_id": f"corr-{page}",
            "manifest_id": MANIFEST,
            "manifest_version": 1,
            "manifest_checksum": MANIFEST_SHA,
            "scope_key": SCOPE,
            "group_kind": group,
            "artifact_id": f"artifact-{page}",
            "artifact_version": 1,
            "artifact_checksum": _sha(f"artifact:{page}"),
            "producer_module": producer,
            "page_key": page,
            "page_number": 1,
            "page_checksum": _sha(f"page:{page}"),
            "expected_item_count": len(items),
            "idempotency_key": f"{ORG}:{MANIFEST}:{page}",
            "reference_validation_receipt": {
                "receipt_id": "reference-receipt-1",
                "receipt_checksum": "d" * 64,
                "reference_set_root": "e" * 64,
            },
            "items": items,
            "member_output_refs": list(refs),
        }
    )


def _ref(entity_id: str, entity_type: str, record: str) -> dict[str, str]:
    return {
        "member_version_id": _sha(f"version:{entity_id}:{record}"),
        "entity_id": entity_id,
        "entity_type": entity_type,
        "output_checksum": _sha(f"output:{record}"),
    }


@pytest.fixture
def store(sqlite_session: Session) -> tuple[Session, int]:
    repository = SqlCuratedRepository(sqlite_session)
    write = WriteCuratedPage(repository, _References(), MemoryAuditAppender())
    records = _page(
        "records",
        "NORMALIZED_RECORDS",
        "L2-M04",
        [
            _record(
                "c1",
                full_name="Trần Thị Anna",
                email="Anna@Example.test",
                phone="+84 90 0011138",
                customer_code="qh-cust-000001",
            ),
            _record("c2", full_name="Trần Văn Anh", customer_code="QH-CUST-000002"),
            # An order record names its buyer: the name identifies the CUSTOMER, not the ORDER.
            _record("o1", order_id="QH-ORD-0000001", full_name="Trần Thị Anna"),
        ],
    )
    entities = _page(
        "entities",
        "ENTITY_RESOLUTION",
        "L2-M05",
        [
            _entity(ANNA, "CUSTOMER"),
            _entity(ANH, "CUSTOMER"),
            _entity(ORDER, "ORDER"),
            _member(ANNA, "c1"),
            _member(ANH, "c2"),
            _member(ORDER, "o1"),
            _member(ANNA, "o1"),
        ],
        [
            _ref(ANNA, "CUSTOMER", "c1"),
            _ref(ANH, "CUSTOMER", "c2"),
            _ref(ORDER, "ORDER", "o1"),
            _ref(ANNA, "CUSTOMER", "o1"),
        ],
    )
    # Entities first: the index joins whichever side arrives later.
    assert write.execute(entities).status == "COMMITTED"
    assert write.execute(records).status == "COMMITTED"
    assert write.execute(records).status == "UNCHANGED"  # a replay adds no index rows
    applied = ApplyVisibility(repository).execute(
        CuratedVisibilityCommandV1(
            command_id="command-1",
            command_checksum="f" * 64,
            organization_id=ORG,
            correlation_id="corr-vis",
            action="ACTIVATE_HEAD",
            scope_key=SCOPE,
            manifest_id=MANIFEST,
            manifest_version=1,
            manifest_checksum=MANIFEST_SHA,
            receipt_id="receipt-1",
            receipt_checksum="f" * 64,
            expected_projection_version=0,
            issued_at=datetime.now(UTC),
        )
    )
    assert applied.status == "APPLIED"
    return sqlite_session, int(applied.projection_version)


def _lookup(store: tuple[Session, int], **query: Any) -> list[str]:
    session, projection = store
    request = CuratedReadRequestV1.model_validate(
        {
            "organization_id": ORG,
            "correlation_id": "corr-read",
            "authorization": {
                "principal_id": "agent",
                "roles": ["curated-reader"],
                "data_scopes": [SCOPE],
                "purpose_code": "COMPLAINT_HANDLING",
                "policy_version": "1",
            },
            "visibility": {
                "mode": "CURRENT",
                "scope_key": SCOPE,
                "manifest_id": MANIFEST,
                "manifest_version": 1,
                "manifest_checksum": MANIFEST_SHA,
                "receipt_id": "receipt-1",
                "receipt_checksum": "f" * 64,
                "projection_version": projection,
            },
            "query": {"query_kind": "LOOKUP_ENTITY", **query},
            "limit": 10,
        }
    )
    page = SqlCuratedProjectionReader(session, CursorCodec(b"k" * 32)).read(request)
    return sorted(item.body.entity_id for item in page.items)  # type: ignore[union-attr]


def test_exact_and_prefix_names_ignore_accents_and_case(store: tuple[Session, int]) -> None:
    assert _lookup(store, key_kind="NAME", value="tran thi anna") == [ANNA]
    assert _lookup(store, key_kind="NAME", value="TRẦN THỊ ANNA") == [ANNA]
    # A prefix shared by two customers is ambiguous: both come back.
    assert _lookup(store, key_kind="NAME", value="Trần", match="PREFIX") == [ANNA, ANH]
    assert _lookup(store, key_kind="NAME", value="Nguyễn") == []


def test_codes_email_and_phone_resolve_their_entity_type(store: tuple[Session, int]) -> None:
    assert _lookup(store, key_kind="CODE", value="QH-CUST-000001") == [ANNA]
    assert _lookup(store, key_kind="CODE", value="qh-ord-0000001") == [ORDER]
    assert _lookup(store, key_kind="EMAIL", value="anna@example.test") == [ANNA]
    assert _lookup(store, key_kind="PHONE", value="090 001 1138") == [ANNA]
    # The buyer name on the order record never names the ORDER entity.
    assert _lookup(store, key_kind="NAME", value="Tran Thi Anna", entity_types=["ORDER"]) == []
    assert _lookup(store, key_kind="CODE", value="QH-ORD-0000001", entity_types=["CUSTOMER"]) == []


def test_index_stores_only_normalized_or_hashed_keys(store: tuple[Session, int]) -> None:
    session, _ = store
    values = set(session.execute(select(RECORD_LOOKUP_KEYS.c.key_value)).scalars())
    assert fold_name("Trần Thị Anna") in values and hash_phone("+84900011138") in values
    assert not any("@" in value for value in values)  # e-mail is never stored in clear
    refs = session.execute(select(func.count()).select_from(MEMBER_OUTPUT_REFS)).scalar_one()
    assert refs == 4


def test_invalid_lookup_values_are_rejected() -> None:
    from pydantic import ValidationError

    from data_platform.layer3_storage.m01_curated_store.public.v1.read import LookupEntityQueryV1

    with pytest.raises(ValidationError):
        LookupEntityQueryV1(key_kind="CODE", value="QH", match="PREFIX")
    with pytest.raises(ValidationError):
        LookupEntityQueryV1(key_kind="EMAIL", value="no-at-sign")
    with pytest.raises(ValidationError):
        LookupEntityQueryV1(key_kind="NAME", value="!!!")


def _records_of(store: tuple[Session, int], entity_id: str) -> list[str]:
    session, projection = store
    request = CuratedReadRequestV1.model_validate(
        {
            "organization_id": ORG,
            "correlation_id": "corr-records",
            "authorization": {
                "principal_id": "agent",
                "roles": ["curated-reader"],
                "data_scopes": [SCOPE],
                "purpose_code": "COMPLAINT_HANDLING",
                "policy_version": "1",
            },
            "visibility": {
                "mode": "CURRENT",
                "scope_key": SCOPE,
                "manifest_id": MANIFEST,
                "manifest_version": 1,
                "manifest_checksum": MANIFEST_SHA,
                "receipt_id": "receipt-1",
                "receipt_checksum": "f" * 64,
                "projection_version": projection,
            },
            "query": {"query_kind": "LIST_ENTITY_RECORDS", "entity_id": entity_id},
            "limit": 10,
        }
    )
    page = SqlCuratedProjectionReader(session, CursorCodec(b"k" * 32)).read(request)
    return sorted(item.body.source_record_reference for item in page.items)  # type: ignore[union-attr]


def test_entity_records_are_the_records_its_members_were_resolved_from(
    store: tuple[Session, int],
) -> None:
    assert _records_of(store, ANNA) == ["c1", "o1"]  # her customer record and her order record
    assert _records_of(store, ORDER) == ["o1"]
    assert _records_of(store, "ent_" + "9" * 32) == []
