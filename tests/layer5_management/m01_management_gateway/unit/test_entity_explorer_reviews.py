"""Explorer review status, in-place decisions and the durable snapshot."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    DecideEntityReviewRequestV1,
    EntityReviewAction,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.entity_explorer import (
    EntityExplorer,
)
from tests.layer2_processing.m05_entity_resolution.unit.test_typed_resolution import ORG
from tests.layer5_management.m01_management_gateway.unit.test_entity_explorer import _explorer


def _approve(resolution: Any, review: dict[str, Any]) -> tuple[list[dict[str, Any]], list[Any]]:
    """Approve every requirement of one review group, as the gateway does."""
    decisions: list[dict[str, Any]] = []
    for requirement_id in review["requirement_ids"]:
        outcome = resolution.decide_review(
            DecideEntityReviewRequestV1(
                organization_id=ORG,
                review_requirement_id=requirement_id,
                action=EntityReviewAction.APPROVE,
                actor_id="reviewer-1",
                note="đã xác minh",
            )
        )
        decisions.append(outcome.decision.model_dump(mode="json"))
    with resolution.uow_factory() as uow:
        found = uow.store.get_many(
            "relations", ORG, tuple({item["relation_id"] for item in decisions})
        )
    return decisions, [item.model_dump(mode="json") for item in found.values()]


def test_reviews_start_pending_and_an_approval_is_applied_in_place() -> None:
    explorer, resolution = _explorer()
    (pending,) = explorer.reviews(ORG)["items"]
    assert pending["status"] == "PENDING"
    assert explorer.summary(ORG)["reviews_pending"] == 1

    assert pending["requirement_count"] == 2
    decisions, relations = _approve(resolution, pending)
    review = explorer.apply_review_decisions(ORG, decisions, relations)

    assert review is not None and review["status"] == "APPROVED"
    assert review["decision"]["actor_id"] == "reviewer-1"
    summary = explorer.summary(ORG)
    assert summary["reviews_pending"] == 0 and summary["reviews_approved"] == 1
    assert summary["relations_by_type"]["PLACED"] == 2
    assert explorer.reviews(ORG, review_status="PENDING")["total"] == 0
    assert explorer.reviews(ORG, review_status="APPROVED")["total"] == 1
    customer = next(
        item
        for item in explorer.entities(ORG, entity_type="CUSTOMER")["items"]
        if item["relation_counts"].get("PLACED")
    )
    assert customer["relation_counts"]["PLACED"] == 2
    assert not customer["in_review"]


def test_a_rebuild_reads_durable_decisions(tmp_path: Path) -> None:
    explorer, resolution = _explorer()
    (pending,) = explorer.reviews(ORG)["items"]
    _approve(resolution, pending)

    rebuilt = explorer._load(ORG)

    assert [item["status"] for item in rebuilt.reviews] == ["APPROVED"]
    assert rebuilt.summary["reviews_approved"] == 1


def test_snapshot_round_trip_serves_the_index_after_a_restart(tmp_path: Path) -> None:
    explorer, resolution = _explorer()
    index = explorer._indexes[ORG]
    durable = EntityExplorer(resolution, explorer._sources, cache_root=tmp_path)
    durable._save(ORG, index)

    restarted = EntityExplorer(resolution, explorer._sources, cache_root=tmp_path)
    restored = restarted._restore(ORG)

    assert restored is not None
    assert restored.summary == index.summary
    assert restored.order == index.order
    assert set(restored.entities) == set(index.entities)
    entity_id = index.order[0]
    restarted._indexes[ORG] = restored
    assert restarted.entity(ORG, entity_id) == explorer.entity(ORG, entity_id)
