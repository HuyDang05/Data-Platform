from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.authorization import authorize_read
from data_platform.layer3_storage.m01_curated_store.application.commands.apply_visibility import (
    ApplyVisibility,
)
from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    MANIFEST_BINDINGS,
    Base,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    AuthorizationContextV1,
    CuratedVisibilityCommandV1,
    CuratedWriteRequestV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.read import CurrentVisibilityV1
from data_platform.layer3_storage.m01_curated_store.public.v1.write import SemanticFactV1

SHA = "a" * 64


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        references = values["reference_ids"]
        assert isinstance(references, tuple)
        return ReferenceValidationResult(True, references)


@pytest.fixture
def cp03_session() -> Session:
    engine = create_engine("sqlite://")
    connection = engine.connect().execution_options(schema_translate_map={"layer3_curated": None})
    Base.metadata.create_all(connection)
    session = Session(bind=connection, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        connection.close()
        engine.dispose()


def _base_values() -> dict[str, Any]:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    return json.loads(path.read_text())["valid"]


def _request(
    items: list[dict[str, Any]],
    *,
    manifest_version: int,
    group_kind: str,
    producer: str,
    artifact: str,
    page: str,
) -> CuratedWriteRequestV1:
    values = _base_values()
    values.update(
        manifest_id=f"manifest-{manifest_version}",
        manifest_version=manifest_version,
        manifest_checksum=str(manifest_version) * 64,
        group_kind=group_kind,
        producer_module=producer,
        artifact_id=artifact,
        artifact_checksum=(artifact[-1] if artifact[-1].isdigit() else "b") * 64,
        page_key=page,
        page_checksum=(page[-1] if page[-1].isdigit() else "c") * 64,
        idempotency_key=f"org-demo:manifest-{manifest_version}:{artifact}:{page}",
        expected_item_count=len(items),
        items=items,
    )
    return CuratedWriteRequestV1.model_validate(values)


def _item_base(row_key: str, item_type: str) -> dict[str, Any]:
    return {
        "item_type": item_type,
        "row_key": row_key,
        "item_version": 1,
        "item_checksum": "f" * 64,
        "classification": {"level": "INTERNAL", "binding_ref": "class-cp03"},
        "evidence_reference_ids": ["evidence-cp03"],
        "source_reference_ids": ["source-cp03"],
        "source_asset_id": "fixture-cp03",
    }


def _entity(entity_id: str, entity_type: str, *, version: int = 1) -> dict[str, Any]:
    item = _item_base(f"{entity_type.lower()}:{entity_id}:v{version}", "CANONICAL_ENTITY")
    item.update(
        entity_id=entity_id,
        entity_type=entity_type,
        entity_version=version,
        snapshot_checksum=str(version) * 64,
        attributes={},
    )
    return item


def _document(index: int) -> dict[str, Any]:
    item = _item_base(f"pdf:quang-huy:{index:03d}", "DOCUMENT_ELEMENT")
    item.update(
        source_asset_id="quang-huy-customer-360.pdf",
        document_id="pdf-quang-huy-360",
        element_id=f"paragraph-{index:03d}",
        reading_order=index,
        role="PARAGRAPH",
        page_number=((index - 1) // 10) + 1,
        text=f"Sanitized customer evidence paragraph {index}",
        text_checksum=f"{index:064x}",
        citation_locator={"page": ((index - 1) // 10) + 1, "ordinal": index},
    )
    return item


def _visibility(
    request: CuratedWriteRequestV1,
    *,
    expected_projection: int,
    previous_manifest: int | None,
) -> CuratedVisibilityCommandV1:
    return CuratedVisibilityCommandV1(
        command_id=f"activate-{request.manifest_version}",
        command_checksum=str(request.manifest_version) * 64,
        organization_id=request.organization_id,
        correlation_id=f"cp03-visibility-{request.manifest_version}",
        action="ACTIVATE_HEAD",
        scope_key=request.scope_key,
        manifest_id=request.manifest_id,
        manifest_version=request.manifest_version,
        manifest_checksum=request.manifest_checksum,
        receipt_id=f"completed-receipt-{request.manifest_version}",
        receipt_checksum=SHA,
        expected_previous_manifest_version=previous_manifest,
        expected_projection_version=expected_projection,
        issued_at=datetime.now(UTC),
    )


@pytest.mark.e2e
def test_cp03_curated_store_checkpoint_scenarios(cp03_session: Session) -> None:
    repository = SqlCuratedRepository(cp03_session)
    writer = WriteCuratedPage(repository, _References(), MemoryAuditAppender())

    customer_360 = [
        _entity("customer-quang-huy", "CUSTOMER"),
        _entity("order-qh-001", "ORDER"),
        _entity("ticket-qh-001", "TICKET_COMPLAINT"),
    ]
    m05 = _request(
        customer_360,
        manifest_version=1,
        group_kind="ENTITY_RESOLUTION",
        producer="L2-M05",
        artifact="artifact-entity-1",
        page="page-1",
    )
    documents = _request(
        [_document(index) for index in range(1, 121)],
        manifest_version=1,
        group_kind="NORMALIZED_TEXT",
        producer="L2-M04",
        artifact="artifact-document-2",
        page="page-2",
    )
    fact_item = _item_base("fact:customer-quang-huy:open-ticket", "SEMANTIC_FACT")
    fact_item.update(
        fact_id="fact-qh-open-ticket",
        fact_key="customer.has_open_ticket",
        value=True,
        subject_ids=["customer-quang-huy"],
        processors=["RULE"],
        confidence_bp=9800,
        disposition="ACCEPTED",
        acceptance_basis="MACHINE",
    )
    facts = _request(
        [fact_item],
        manifest_version=1,
        group_kind="SEMANTIC_ARTIFACTS",
        producer="L2-M06",
        artifact="artifact-fact-3",
        page="page-3",
    )

    results = [writer.execute(request) for request in (m05, documents, facts)]
    assert [result.accepted_count for result in results] == [3, 120, 1]
    assert all(result.status == "COMMITTED" for result in results)
    replay = writer.execute(documents)
    assert replay.status == "UNCHANGED" and replay.unchanged_count == 120

    conflicting = documents.model_copy(update={"page_checksum": "9" * 64})
    conflict = writer.execute(conflicting)
    assert conflict.status == "FAILED"
    assert conflict.error is not None and conflict.error.code == "L3-M01-INTEGRITY-CONFLICT"

    rejected_fact = dict(fact_item, disposition="REJECTED")
    with pytest.raises(ValidationError):
        SemanticFactV1.model_validate(rejected_fact)

    cp03_session.execute(
        update(MANIFEST_BINDINGS)
        .where(MANIFEST_BINDINGS.c.manifest_id == "manifest-1")
        .values(completeness="PARTIAL")
    )
    cp03_session.commit()
    manifest_v1 = repository.get_manifest("org-demo", "manifest-1", 1)
    assert manifest_v1 is not None and manifest_v1.completeness == "PARTIAL"
    activated_v1 = ApplyVisibility(repository).execute(
        _visibility(m05, expected_projection=0, previous_manifest=None)
    )
    assert activated_v1.status == "APPLIED"

    visibility = CurrentVisibilityV1(
        scope_key="customer-360",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum="1" * 64,
        receipt_id="completed-receipt-1",
        receipt_checksum=SHA,
        projection_version=1,
    )
    allowed = authorize_read(
        "org-demo",
        AuthorizationContextV1(
            principal_id="support-1",
            roles=("analyst",),
            data_scopes=("customer-360",),
            purpose_code="customer-support",
            policy_version="policy-1",
        ),
        visibility,
        classification="INTERNAL",
    )
    denied = authorize_read(
        "org-demo",
        AuthorizationContextV1(
            principal_id="guest-1",
            roles=("guest",),
            data_scopes=("customer-360",),
            purpose_code="customer-support",
            policy_version="policy-1",
        ),
        visibility,
        classification="INTERNAL",
    )
    assert allowed.allowed and not denied.allowed

    m05_v2 = _request(
        [_entity("customer-quang-huy", "CUSTOMER", version=2)],
        manifest_version=2,
        group_kind="ENTITY_RESOLUTION",
        producer="L2-M05",
        artifact="artifact-entity-4",
        page="page-4",
    )
    assert writer.execute(m05_v2).status == "COMMITTED"
    activated_v2 = ApplyVisibility(repository).execute(
        _visibility(m05_v2, expected_projection=1, previous_manifest=1)
    )
    assert activated_v2.status == "APPLIED" and activated_v2.projection_version == 2
    memberships = repository.list_memberships("org-demo", "customer-360")
    v1_states = {item.state for item in memberships if item.manifest.manifest_version == 1}
    v2_states = {item.state for item in memberships if item.manifest.manifest_version == 2}
    assert v1_states == {"HISTORICAL"}
    assert v2_states == {"CURRENT"}
