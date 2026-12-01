"""Entity typing, deterministic links, typed relations and document mentions (policy 1.1)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    FieldState,
    InputKind,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer2_processing.m05_entity_resolution.application.runtime_engine import (
    ResolutionRuntimeResult,
)
from data_platform.layer2_processing.m05_entity_resolution.composition import (
    EntityResolutionRuntime,
    build_entity_resolution_runtime,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.policy_catalog import (
    development_commerce_mapping_policy_id,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import DecisionZone, EntityType

ORG = "org-typed"
ARTIFACT = ImmutableArtifactReferenceV1(
    artifact_id=UUID(int=1),
    artifact_kind="RAW_ENVELOPE_COLLECTION",
    artifact_version=1,
    checksum_sha256="a" * 64,
)
_SEQUENCE = iter(range(1, 10**9))


def _hex() -> str:
    return f"{next(_SEQUENCE):064x}"


def _value(value: str | list[str]) -> NormalizedValueV1:
    if isinstance(value, list):
        return NormalizedValueV1(
            kind=ValueKind.ARRAY,
            items=tuple(NormalizedValueV1(kind=ValueKind.TEXT, value=item) for item in value),
        )
    return NormalizedValueV1(kind=ValueKind.TEXT, value=value)


def _field(path: str, value: str | list[str]) -> NormalizedFieldV1:
    return NormalizedFieldV1(
        field_id=_hex(),
        canonical_path=path,
        state=FieldState.VALID,
        value=_value(value),
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=ARTIFACT,
                source_identity="source",
                source_path=path,
                raw_value_checksum=_hex(),
            ),
        ),
        mapping_rule_id=path.strip("/").replace("/", "."),
        transformation_reason="TEST_FIXTURE",
        field_checksum=_hex(),
    )


def _bindings(mapping_policy_id: str, input_kind: InputKind) -> dict[str, object]:
    return {
        "input_binding": NormalizationInputBindingV1(
            organization_id=ORG,
            input_kind=input_kind,
            artifact=ARTIFACT.model_copy(update={"artifact_kind": input_kind.value}),
            source={
                "source_id": UUID(int=10),
                "config_version_id": UUID(int=3),
                "manifest_id": UUID(int=4),
                "manifest_version": 1,
                "reference_id": UUID(int=5),
                "asset_id": "asset",
            },
            upstream_batch_checksum="a" * 64,
            input_binding_digest="b" * 64,
            **(
                {"document_version_id": "9" * 64, "parser_lineage_root": "8" * 64}
                if input_kind == InputKind.DOCUMENT_EXTRACTION_BATCH
                else {}
            ),
        ),
        "policy_binding": PolicyBindingV1(
            normalization_policy_id="development-normalization",
            normalization_policy_version="1.0",
            normalization_policy_checksum="c" * 64,
            mapping_policy_id=mapping_policy_id,
            mapping_policy_version="1.0",
            mapping_policy_checksum="d" * 64,
            binding_digest="e" * 64,
        ),
    }


def record(collection: str, **values: str | list[str]) -> NormalizedRecordV1:
    mapping = development_commerce_mapping_policy_id(collection, "RAW_ENVELOPE_COLLECTION")
    return NormalizedRecordV1(
        organization_id=ORG,
        run_id=UUID(int=20),
        step_run_id=UUID(int=30),
        output_id=_hex(),
        output_version=1,
        **_bindings(mapping, InputKind.RAW_ENVELOPE_COLLECTION),  # type: ignore[arg-type]
        completeness=Completeness.COMPLETE,
        fields=tuple(_field(f"/{path}", value) for path, value in values.items()),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 3, tzinfo=UTC),
        output_checksum=_hex(),
        source_record_id=_hex(),
    )


def document(*lines: str) -> NormalizedArtifactV1:
    elements = tuple(
        NormalizedDocumentElementV1(
            document_element_id=UUID(int=next(_SEQUENCE)),
            element_kind=DocumentElementKind.TEXT_BLOCK,
            reading_order=position,
            citation_locator_id=UUID(int=next(_SEQUENCE)),
            fields=(_field("/text", line),),
            element_checksum=_hex(),
        )
        for position, line in enumerate(lines, 1)
    )
    return NormalizedArtifactV1(
        organization_id=ORG,
        run_id=UUID(int=21),
        step_run_id=UUID(int=31),
        output_id=_hex(),
        output_version=1,
        **_bindings(  # type: ignore[arg-type]
            "development-document_extraction_batch-mapping", InputKind.DOCUMENT_EXTRACTION_BATCH
        ),
        completeness=Completeness.COMPLETE,
        fields=tuple(item for element in elements for item in element.fields),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 3, tzinfo=UTC),
        output_checksum=_hex(),
        document_version_id=_hex(),
        elements=elements,
    )


def runtime() -> EntityResolutionRuntime:
    return build_entity_resolution_runtime(organization_id=ORG)


def zones(result: ResolutionRuntimeResult) -> Counter[tuple[str, tuple[str, ...]]]:
    return Counter((item.decision_zone.value, item.reason_codes) for item in result.decisions)


def test_collections_are_typed_and_order_facts_are_explicitly_out_of_scope() -> None:
    engine = runtime().engine

    result = engine.execute(
        (
            record("channel_customers", customer_code="QH-CUST-000001"),
            record("orders", order_id="QH-ORD-0000001", customer_code="QH-CUST-000001"),
            record("tickets", ticket_id="QH-TKT-0000001", customer_code="QH-CUST-000001"),
            record("payments", payment_id="QH-PAY-0000001", order_id="QH-ORD-0000001"),
            record("order_events", idempotency_key="qh:QH-EVT-1", aggregate_id="QH-ORD-0000001"),
        ),
        "f" * 64,
    )

    assert Counter(item.entity_type for item in result.members) == {
        EntityType.CUSTOMER: 1,
        EntityType.ORDER: 1,
        EntityType.TICKET_COMPLAINT: 1,
    }
    assert result.out_of_scope == {"ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY": 2}


def test_same_customer_code_links_deterministically_but_a_shared_phone_never_does() -> None:
    engine = runtime().engine

    result = engine.execute(
        (
            record("channel_customers", customer_code="QH-CUST-000001", phone="+84880000000"),
            record("channel_customers", customer_code="QH-CUST-000001", full_name="Bảo Đặng"),
            record("channel_customers", customer_code="QH-CUST-000002", phone="+84880000000"),
        ),
        "f" * 64,
    )

    assert zones(result) == {
        ("AUTO_LINK", ("DETERMINISTIC_SAME_TRUSTED_IDENTIFIER",)): 1,
        ("NO_LINK", ("FATAL_CONFLICT",)): 1,
    }
    assert sorted(len(item.member_version_ids) for item in result.snapshots) == [1, 2]
    assert not result.review_requirements


def test_same_code_with_a_different_name_is_reviewed_not_dropped() -> None:
    engine = runtime().engine

    result = engine.execute(
        (
            record("channel_customers", customer_code="QH-CUST-000009", full_name="Mai Trần"),
            record("channel_customers", customer_code="QH-CUST-000009", full_name="Lan Phạm"),
        ),
        "f" * 64,
    )

    assert zones(result) == {
        ("NEEDS_REVIEW", ("TRUSTED_IDENTIFIER_MATCH", "REVIEWABLE_CONFLICT")): 1
    }
    assert len(result.review_requirements) == 1


def _placed(results: list[ResolutionRuntimeResult]) -> list[tuple[str, str]]:
    return [
        (item.source_ref, item.target_ref)
        for result in results
        for item in result.relations
        if item.relation_type.value == "PLACED"
    ]


def test_order_is_placed_by_its_customer_whichever_collection_runs_first() -> None:
    for customers_first in (True, False):
        engine = runtime().engine
        customers = (
            record("channel_customers", customer_code="QH-CUST-000001"),
            record("channel_customers", customer_code="QH-CUST-000001"),
        )
        orders = (record("orders", order_id="QH-ORD-0000001", customer_code="QH-CUST-000001"),)
        pages = [customers[:1], customers[1:], orders]
        if not customers_first:
            pages = [orders, customers[:1], customers[1:]]

        results = [engine.execute(page, "f" * 64) for page in pages]

        placed = _placed(results)
        # Two profiles of one customer are one entity: exactly one relation.
        assert len(placed) == 1, customers_first
        customer_entity, order_entity = placed[0]
        assert customer_entity.startswith("ent_") and order_entity.startswith("ent_")
        assert customer_entity != order_entity


def test_guest_order_contact_match_is_only_a_review_proposal() -> None:
    engine = runtime().engine
    engine.execute(
        (record("channel_customers", customer_code="QH-CUST-000001", phone="+8490000000"),),
        "f" * 64,
    )

    result = engine.execute(
        (
            record("orders", order_id="QH-ORD-0000009", phone="+8490000000"),
            # Has a customer code: linked by the code only, never by phone.
            record(
                "orders",
                order_id="QH-ORD-0000010",
                customer_code="QH-CUST-000777",
                phone="+8490000000",
            ),
        ),
        "f" * 64,
    )

    assert zones(result) == {("NEEDS_REVIEW", ("TYPED_RELATION_REVIEW_REQUIRED",)): 1}
    assert not result.relations
    assert len(result.review_requirements) == 1


def test_ticket_is_raised_by_its_customer_and_concerns_every_referenced_order() -> None:
    engine = runtime().engine
    engine.execute(
        (
            record("channel_customers", customer_code="QH-CUST-000001"),
            record("orders", order_id="QH-ORD-0000001", customer_code="QH-CUST-000001"),
            record("orders", order_id="QH-ORD-0000002", customer_code="QH-CUST-000001"),
        ),
        "f" * 64,
    )

    result = engine.execute(
        (
            record(
                "tickets",
                ticket_id="QH-TKT-0000001",
                customer_code="QH-CUST-000001",
                order_refs=["QH-ORD-0000001", "QH-ORD-0000002"],
            ),
        ),
        "f" * 64,
    )

    assert Counter(item.relation_type.value for item in result.relations) == {
        "RAISED_BY": 1,
        "CONCERNS_ORDER": 2,
    }


def test_document_mentions_are_extracted_corefer_and_link_to_the_named_customer() -> None:
    engine = runtime().engine
    customer = engine.execute(
        (
            record(
                "channel_customers",
                customer_code="QH-CUST-000001",
                email="kh000001@quanghuy.test",
            ),
        ),
        "f" * 64,
    )
    customer_entity = customer.snapshots[0].entity_id

    first = engine.execute(
        (
            document(
                "Ngày 08/09/2026 tiếp nhận hồ sơ QH-TKT-2026-000001 do",
                "khách QH-CUST-000001 liên hệ về đơn QH-ORD-2026-000001; liên hệ",
                "khach0001@quanghuy.test và +84980000001 tại khu vực Đà Nẵng.",
                "Không có mã nào ở dòng này.",
            ),
        ),
        "f" * 64,
    )
    second = engine.execute((document("Bản cập nhật: khách QH-CUST-000001 xác nhận."),), "f" * 64)

    assert Counter(item.mention_type for item in first.members) == {
        "TICKET_NUMBER": 1,
        "CUSTOMER_CODE": 1,
        "ORDER_NUMBER": 1,
        "EMAIL": 1,
        "PHONE": 1,
    }
    assert all(item.entity_type == EntityType.DOCUMENT_MENTION for item in first.members)
    mentions = [item for item in first.relations if item.relation_type.value == "MENTIONS"]
    assert [item.target_ref for item in mentions] == [customer_entity]
    # The later mention of the same code corefers with the first one, so the
    # document-to-customer relation is not duplicated.
    assert zones(second)[("AUTO_LINK", ("DETERMINISTIC_SAME_TRUSTED_IDENTIFIER",))] == 1
    assert [len(item.member_version_ids) for item in second.snapshots] == [2]
    assert not second.relations
    assert all(
        item.decision_zone != DecisionZone.AUTO_LINK or item.reason_codes[0].startswith("DET")
        for item in first.decisions
    )


def test_year_form_document_codes_link_to_system_keys_through_policy_aliases() -> None:
    engine = runtime().engine
    order = engine.execute(
        (record("orders", order_id="QH-ORD-0000097", customer_code="QH-CUST-000097"),),
        "f" * 64,
    )
    ticket = engine.execute(
        (record("tickets", ticket_id="QH-TKT-0000097", customer_code="QH-CUST-000097"),),
        "f" * 64,
    )
    order_entity = order.snapshots[0].entity_id
    ticket_entity = ticket.snapshots[0].entity_id

    result = engine.execute(
        (document("Phản ánh liên quan QH-ORD-2026-000097 và hồ sơ QH-TKT-2026-000097."),),
        "f" * 64,
    )

    mentions = {
        item.target_ref for item in result.relations if item.relation_type.value == "MENTIONS"
    }
    assert mentions == {order_entity, ticket_entity}
    # The surface form stays the mention value; the alias is only a lookup key.
    order_mention = next(item for item in result.members if item.mention_type == "ORDER_NUMBER")
    assert order_mention.entity_type == EntityType.DOCUMENT_MENTION


def test_an_alias_without_a_matching_system_key_links_nothing() -> None:
    engine = runtime().engine
    engine.execute(
        (record("orders", order_id="QH-ORD-0000098", customer_code="QH-CUST-000098"),),
        "f" * 64,
    )

    result = engine.execute(
        (document("Đơn QH-ORD-2026-000097 không có trong hệ thống."),), "f" * 64
    )

    assert not [item for item in result.relations if item.relation_type.value == "MENTIONS"]
