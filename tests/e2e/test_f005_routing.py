"""E2E F005 US7: ClassificationRoute on fixtures A/F/G/H without human decisions."""

from __future__ import annotations

import pytest

from data_platform.layer1.domain.classification import ClassificationMode
from data_platform.layer1.domain.routing import (
    ALLOWED_ROUTES,
    ROUTE_BLOCKED,
    ROUTE_NEEDS_MORE_CONTEXT,
    ROUTE_PENDING_REVIEW,
    ROUTE_PROVISIONAL,
)
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
from e2e.test_f005_confidence_conflict import _execute

_HUMAN_KEYS = {
    "assignee",
    "reviewer",
    "review_decision",
    "approved_by",
    "human_decision",
    "ReviewTask",
}


def _assert_f005_handoff(proposal: dict[str, object]) -> None:
    assert proposal["state"] in {"PROPOSED", "BLOCKED"}
    assert proposal["route_recommendation"] in ALLOWED_ROUTES
    assert not (_HUMAN_KEYS & set(proposal))


@pytest.mark.e2e
def test_fixture_a_route_is_provisional_or_review() -> None:
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("ma_nv", "hsl", "bhxh", "ngay_hl"),
        database="ERP_DB",
        object_name="tbl_24",
        llm=FakeStructuredLlmClassifier(),
        package=True,
    )
    proposal = next(iter(unit.proposals.values()))
    _assert_f005_handoff(proposal)
    assert proposal["state"] == "PROPOSED"
    # AC-035: employee-identifier PII must not auto-provisional. AC-036: min claim
    # below 0.60 (LLM-only crumbs capped at 0.49) yields NEEDS_MORE_CONTEXT.
    assert proposal["route_recommendation"] in {ROUTE_PENDING_REVIEW, ROUTE_NEEDS_MORE_CONTEXT}
    assert proposal["route_recommendation"] != ROUTE_PROVISIONAL
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)


@pytest.mark.e2e
def test_fixture_f_high_conflict_is_pending_review() -> None:
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("ma_nv", "hsl", "bhxh", "ngay_hl"),
        database="ERP_DB",
        object_name="tbl_24",
        llm=FakeStructuredLlmClassifier(),
        verified=[
            {
                "annotation_id": "ann-finance",
                "claim_type": "DOMAIN",
                "proposed_value": "Finance",
                "term_id": "term.domain.finance",
                "target_level": "ASSET",
                "target_field_path": None,
            }
        ],
    )
    proposal = next(iter(unit.proposals.values()))
    _assert_f005_handoff(proposal)
    assert proposal["route_recommendation"] == ROUTE_PENDING_REVIEW
    assert proposal["route_reason_code"] == "HIGH_CONFLICT"


@pytest.mark.e2e
def test_fixture_g_needs_more_context() -> None:
    unit = _execute(
        mode=ClassificationMode.RULE_ONLY,
        fields=("col_x", "col_y"),
        database="X",
        object_name="tbl_zz",
    )
    proposal = next(iter(unit.proposals.values()))
    _assert_f005_handoff(proposal)
    assert proposal["route_recommendation"] == ROUTE_NEEDS_MORE_CONTEXT


@pytest.mark.e2e
def test_fixture_h_is_blocked() -> None:
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("api_key",),
        database="OPS",
        object_name="tokens",
        llm=FakeStructuredLlmClassifier(),
    )
    proposal = next(iter(unit.proposals.values()))
    _assert_f005_handoff(proposal)
    assert proposal["state"] == "BLOCKED"
    assert proposal["route_recommendation"] == ROUTE_BLOCKED
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
