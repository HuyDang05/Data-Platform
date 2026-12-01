"""Enriched profiles join M05 entities, document mentions and M06 artifacts."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from data_platform.layer5_management.m01_management_gateway.pipeline import semantic_profiles


def _entity(entity_id: str, entity_type: str, title: str, members: list[str] | None = None) -> Any:
    return SimpleNamespace(
        entity_id=entity_id,
        entity_type=entity_type,
        title=title,
        subtitle=None,
        sources=["NoSQL-MongoDB"],
        golden=[{"role": "TRUSTED_IDENTIFIER", "value": title}],
        member_ids=members or [],
        search=title.casefold(),
    )


def _index() -> Any:
    customer = _entity("ent_c", "CUSTOMER", "QH-CUST-000097")
    order = _entity("ent_o", "ORDER", "QH-ORD-0000097")
    mention = _entity("ent_m", "DOCUMENT_MENTION", "QH-ORD-2026-000097", ["m1"])
    return SimpleNamespace(
        entities={item.entity_id: item for item in (customer, order, mention)},
        order=["ent_c", "ent_o", "ent_m"],
        relations={
            "ent_c": [{"type": "PLACED", "direction": "OUT", "other": "ent_o"}],
            "ent_o": [
                {"type": "PLACED", "direction": "IN", "other": "ent_c"},
                {"type": "MENTIONS", "direction": "IN", "other": "ent_m"},
            ],
            "ent_m": [{"type": "MENTIONS", "direction": "OUT", "other": "ent_o"}],
        },
        members={
            "m1": SimpleNamespace(
                asset_id="pdf-107",
                element_id="el-1",
                reading_order=1,
                values={
                    "ORDER_REFERENCE": "QH-ORD-2026-000097",
                    "MENTION_KEY": "ORDER_NUMBER:QH-ORD-2026-000097",
                },
                references={"ORDER_REFERENCE": ["QH-ORD-2026-000097", "QH-ORD-0000097"]},
                output_checksum="c" * 64,
            )
        },
        elements={"el-1": {"text": "Phản ánh liên quan QH-ORD-2026-000097", "reading_order": 1}},
    )


def _head(artifact_id: str, key: str, subject: str, **extra: Any) -> dict[str, Any]:
    return {"artifact_id": artifact_id, "semantic_key": key, "subject_id": subject, **extra}


HEADS = [
    _head("a-count", "customer.order_count", "ent_c"),
    _head("a-placed", "relation.placed", "ent_c", object_id="ent_o"),
    _head("a-type", "document.type", "out-107", source_batch_id="batch-107"),
    _head("a-topic", "document.topic.refund", "out-107", source_batch_id="batch-107"),
    _head("a-summary", "document.summary", "out-107", source_batch_id="batch-107"),
]


def _load(ids: list[str]) -> list[dict[str, Any]]:
    return [
        {"artifact_id": item, "semantic_key": key, "disposition": "ACCEPTED"}
        for item in ids
        for key in [next(row["semantic_key"] for row in HEADS if row["artifact_id"] == item)]
    ]


def test_a_customer_profile_reaches_documents_through_its_orders() -> None:
    heads = semantic_profiles.build_head_index(HEADS, {"batch-107": "pdf-107"}, len(HEADS))

    profile = semantic_profiles.entity_profile(
        _index(), "ent_c", heads, _load, {"pdf-107": "QH-DOC-0107.pdf"}
    )

    assert profile is not None
    assert [item["artifact_id"] for item in profile["facts"]] == ["a-count"]
    (related,) = profile["related"]
    assert related["entity"]["title"] == "QH-ORD-0000097"
    assert related["relation_artifact"]["artifact_id"] == "a-placed"
    (document,) = profile["documents"]
    assert document["document_name"] == "QH-DOC-0107.pdf"
    assert document["document_type"]["artifact_id"] == "a-type"
    assert [item["artifact_id"] for item in document["topics"]] == ["a-topic"]
    assert document["summary"]["artifact_id"] == "a-summary"
    (mention,) = document["mentions"]
    assert mention["identifier"] == "QH-ORD-2026-000097"
    assert mention["aliases"] == ["QH-ORD-0000097"]
    assert mention["via_entity"]["title"] == "QH-ORD-0000097" and not mention["direct"]


def test_a_document_profile_lists_what_it_mentions_and_where() -> None:
    heads = semantic_profiles.build_head_index(HEADS, {"batch-107": "pdf-107"}, len(HEADS))

    profile = semantic_profiles.document_profile(
        _index(), "pdf-107", heads, _load, {"pdf-107": "QH-DOC-0107.pdf"}
    )

    assert profile is not None and profile["document"]["artifacts"] == 3
    (mention,) = profile["mentions"]
    assert mention["line"] == 1 and "QH-ORD-2026-000097" in mention["text"]
    assert [item["title"] for item in mention["linked"]] == ["QH-ORD-0000097"]


def test_search_finds_files_and_business_entities_but_not_raw_mentions() -> None:
    found = semantic_profiles.search(_index(), {"pdf-107": "QH-DOC-0107.pdf"}, "0107")
    assert [(item["kind"], item["id"]) for item in found] == [("DOCUMENT", "pdf-107")]
    found = semantic_profiles.search(_index(), {}, "000097")
    assert {item["id"] for item in found} == {"ent_c", "ent_o"}
