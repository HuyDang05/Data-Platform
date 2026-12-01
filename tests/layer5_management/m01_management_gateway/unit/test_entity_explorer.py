"""The M05 explorer joins entities, source records, PDF lines, decisions and relations."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from data_platform.layer5_management.m01_management_gateway.pipeline.entity_explorer import (
    EntityExplorer,
    ExplorerAsset,
    ExplorerSources,
)
from tests.layer2_processing.m05_entity_resolution.unit.test_typed_resolution import (
    ORG,
    document,
    record,
    runtime,
)


def _explorer() -> tuple[EntityExplorer, Any]:
    resolution = runtime()
    customers = (
        record(
            "channel_customers",
            customer_code="QH-CUST-000081",
            full_name="An Đặng",
            phone="+84880000040",
            source_channel="QH-Web",
        ),
        record(
            "channel_customers",
            customer_code="QH-CUST-000081",
            full_name="An Đặng",
            phone="+84880000040",
            source_channel="QH-Market-A",
        ),
        # Same name, different customer: must stay a separate entity.
        record("channel_customers", customer_code="QH-CUST-002233", full_name="An Đặng"),
    )
    orders = (
        record("orders", order_id="QH-ORD-0004081", customer_code="QH-CUST-000081"),
        record("orders", order_id="QH-ORD-0009999", phone="+84880000040"),
    )
    pdf = document("khách QH-CUST-000081 liên hệ về đơn QH-ORD-2026-000081")
    outputs = (*customers, *orders, pdf)
    for page in (customers, orders, (pdf,)):
        resolution.engine.execute(page, "f" * 64)

    def read_outputs(_artifact: Any) -> Iterator[Any]:
        yield from outputs

    asset = ExplorerAsset(
        "asset", "commerce.collection", "NoSQL-MongoDB", "MONGODB_DOCUMENTS", len(outputs), object()
    )
    explorer = EntityExplorer(
        resolution,
        lambda _organization: ExplorerSources(
            assets={"asset": asset},
            read_outputs=read_outputs,
            out_of_scope={"ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY": 7},
        ),
    )
    explorer._indexes[ORG] = explorer._load(ORG)
    return explorer, resolution


def test_summary_counts_entities_relations_and_decisions() -> None:
    explorer, _ = _explorer()

    summary = explorer.summary(ORG)

    assert summary["entities_by_type"]["CUSTOMER"] == 2
    assert summary["members_by_type"]["CUSTOMER"] == 3
    assert summary["merged_entities_by_type"]["CUSTOMER"] == 1
    assert summary["relations_by_type"] == {"PLACED": 1, "MENTIONS": 1}
    assert summary["reviews"] == 1
    assert summary["decisions_by_zone"]["NO_LINK"] >= 1
    assert summary["cross_source"]["entities_mentioned_in_documents"] == 1
    assert summary["out_of_scope"] == {"ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY": 7}


def test_entity_detail_explains_members_links_relations_and_near_misses() -> None:
    explorer, _ = _explorer()
    found = explorer.entities(ORG, entity_type="CUSTOMER", query="qh-cust-000081", facet=None)
    assert found["total"] == 1
    entity_id = found["items"][0]["entity_id"]

    detail = explorer.entity(ORG, entity_id)

    assert detail is not None
    assert detail["title"] == "An Đặng" and detail["subtitle"] == "QH-CUST-000081"
    golden = {item["role"]: item["value"] for item in detail["golden"]}
    assert golden["TRUSTED_IDENTIFIER"] == "QH-CUST-000081"
    channels = {
        member["record"]["fields"]["/source_channel"]["value"] for member in detail["members"]
    }
    assert channels == {"QH-Web", "QH-Market-A"}
    assert detail["linking"][0]["reason_codes"] == ["DETERMINISTIC_SAME_TRUSTED_IDENTIFIER"]
    relations = {(item["type"], item["direction"]) for item in detail["relations"]}
    assert relations == {("PLACED", "OUT"), ("MENTIONS", "IN")}
    mention = next(item for item in detail["relations"] if item["type"] == "MENTIONS")
    evidence = mention["items"][0]["mentions"][0]
    assert evidence["value"] == "QH-CUST-000081" and "QH-CUST-000081" in evidence["text"]
    assert any(
        item["other_card"]["subtitle"] == "QH-CUST-002233" and item["zone"] == "NO_LINK"
        for item in detail["near_misses"]
    )


def test_review_queue_shows_both_sides_and_the_shared_value() -> None:
    explorer, _ = _explorer()

    page = explorer.reviews(ORG)

    assert page["total"] == 1
    review = page["items"][0]
    assert {"value": "+84880000040"}.items() <= review["matched"][0].items()
    assert {side["entity"]["entity_type"] for side in review["sides"]} == {"CUSTOMER", "ORDER"}
    assert explorer.entities(ORG, facet="review")["total"] == 2


def test_document_mentions_are_titled_by_the_identifier_not_the_mention_key() -> None:
    explorer, _ = _explorer()

    titles = {
        item["title"]
        for item in explorer.entities(ORG, entity_type="DOCUMENT_MENTION", query=None, facet=None)[
            "items"
        ]
    }

    assert titles == {"QH-CUST-000081", "QH-ORD-2026-000081"}
