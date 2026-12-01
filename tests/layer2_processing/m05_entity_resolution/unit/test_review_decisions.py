"""Operator approve/reject of M05 review requirements and their durability."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.layer2_processing.m05_entity_resolution.application.commands.decide_review import (
    ReviewDecisionError,
    classify_candidate,
)
from data_platform.layer2_processing.m05_entity_resolution.composition import (
    EntityResolutionRuntime,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    CandidateKind,
    DecideEntityReviewRequestV1,
    DecisionZone,
    EntityReviewAction,
    RelationType,
)
from tests.layer2_processing.m05_entity_resolution.unit.test_typed_resolution import (
    ORG,
    record,
    runtime,
)


def _guest_order_review(
    resolution: EntityResolutionRuntime,
) -> tuple[str, str, tuple[object, ...]]:
    engine = resolution.engine
    customer = engine.execute(
        (record("channel_customers", customer_code="QH-CUST-000001", phone="+8490000000"),),
        "f" * 64,
    )
    orders = (record("orders", order_id="QH-ORD-0000009", phone="+8490000000"),)
    result = engine.execute(orders, "f" * 64)
    (requirement,) = result.review_requirements
    return requirement.review_requirement_id, customer.snapshots[0].entity_id, orders


def _decide(resolution: EntityResolutionRuntime, requirement_id: str, action: str) -> object:
    assert resolution.decide_review is not None
    return resolution.decide_review(
        DecideEntityReviewRequestV1(
            organization_id=ORG,
            review_requirement_id=requirement_id,
            action=EntityReviewAction(action),
            actor_id="reviewer-1",
            note="Cùng số điện thoại, đã gọi xác minh",
        )
    )


def _relations(resolution: EntityResolutionRuntime) -> list[dict[str, object]]:
    with resolution.uow_factory() as uow:
        rows = uow.store.list_collection("relations", ORG, limit=1000)
    return [item.model_dump(mode="json") if hasattr(item, "model_dump") else item for item in rows]


def test_candidate_kind_is_recovered_from_the_deterministic_candidate_id() -> None:
    resolution = runtime()
    requirement_id, _, _ = _guest_order_review(resolution)
    with resolution.uow_factory() as uow:
        requirement = next(
            item
            for item in uow.store.list_collection("review_requirements", ORG, limit=10)
            if item.review_requirement_id == requirement_id
        )
    assert classify_candidate(requirement) == (CandidateKind.TYPED_RELATION, RelationType.PLACED)


def test_approve_writes_the_placed_relation_and_is_idempotent() -> None:
    resolution = runtime()
    requirement_id, customer_entity, _ = _guest_order_review(resolution)
    assert not [item for item in _relations(resolution) if item["relation_type"] == "PLACED"]

    first = _decide(resolution, requirement_id, "APPROVE")
    again = _decide(resolution, requirement_id, "APPROVE")

    placed = [item for item in _relations(resolution) if item["relation_type"] == "PLACED"]
    assert len(placed) == 1
    assert placed[0]["source_ref"] == customer_entity
    assert first.created and not again.created  # type: ignore[attr-defined]
    assert first.decision.relation_id == placed[0]["relation_id"]  # type: ignore[attr-defined]
    with resolution.uow_factory() as uow:
        decisions = uow.store.list_collection("decisions", ORG, limit=1000)
    human = [item for item in decisions if item.reason_codes == ("HUMAN_REVIEW_APPROVED",)]
    assert len(human) == 1
    assert human[0].decision_zone == DecisionZone.AUTO_LINK
    assert human[0].review_outcome_checksum == first.decision.record_checksum  # type: ignore[attr-defined]


def test_a_decision_is_immutable_and_reject_writes_no_relation() -> None:
    resolution = runtime()
    requirement_id, _, _ = _guest_order_review(resolution)

    rejected = _decide(resolution, requirement_id, "REJECT")
    with pytest.raises(ReviewDecisionError) as conflict:
        _decide(resolution, requirement_id, "APPROVE")

    assert conflict.value.code == "L2-M05-REVIEW-ALREADY-DECIDED"
    assert rejected.decision.relation_id is None  # type: ignore[attr-defined]
    assert not [item for item in _relations(resolution) if item["relation_type"] == "PLACED"]


def test_unknown_requirement_is_reported_safely() -> None:
    resolution = runtime()
    with pytest.raises(ReviewDecisionError) as missing:
        _decide(resolution, "0" * 64, "APPROVE")
    assert missing.value.code == "L2-M05-REVIEW-NOT-FOUND"


def test_a_rerun_honours_the_operator_decision_instead_of_reopening_review() -> None:
    resolution = runtime()
    requirement_id, _, orders = _guest_order_review(resolution)
    _decide(resolution, requirement_id, "APPROVE")

    rerun = resolution.engine.execute(orders, "f" * 64)  # type: ignore[arg-type]

    assert not rerun.review_requirements
    reasons = {item.reason_codes for item in rerun.decisions}
    assert ("HUMAN_REVIEW_APPROVED",) in reasons
    placed = [item for item in _relations(resolution) if item["relation_type"] == "PLACED"]
    assert len(placed) == 1


def test_decided_at_uses_the_injected_clock() -> None:
    resolution = runtime()
    requirement_id, _, _ = _guest_order_review(resolution)
    assert resolution.decide_review is not None
    fixed = datetime(2026, 11, 17, 8, 0, tzinfo=UTC)
    resolution.decide_review._clock = lambda: fixed
    outcome = _decide(resolution, requirement_id, "REJECT")
    assert outcome.decision.decided_at == fixed  # type: ignore[attr-defined]
