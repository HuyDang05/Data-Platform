"""Routing thresholds: 0.60 / 0.85, HIGH conflict, Restricted, no auto-provisional."""

from __future__ import annotations

from data_platform.layer1.domain.routing import (
    ROUTE_BLOCKED,
    ROUTE_NEEDS_MORE_CONTEXT,
    ROUTE_PENDING_REVIEW,
    ROUTE_PROVISIONAL,
    recommend_route,
)


def _claim(
    *,
    confidence: float,
    claim_type: str = "DOMAIN",
    value: str = "HR",
    claim_id: str = "c1",
    severity: str = "NONE",
) -> dict[str, object]:
    return {
        "claim_id": claim_id,
        "claim_type": claim_type,
        "proposed_value": value,
        "confidence": confidence,
        "conflict_severity": severity,
        "term_id": None,
        "explanation": value,
    }


def test_provisional_when_high_confidence_evidence_and_no_restricted() -> None:
    route = recommend_route(
        blocked=False,
        claims=(_claim(confidence=0.85), _claim(confidence=0.91, claim_id="c2")),
        evidence=(
            {"claim_id": "c1", "evidence_kind": "RULE_SIGNAL"},
            {"claim_id": "c2", "evidence_kind": "GLOSSARY_TERM"},
        ),
    )
    assert route.recommendation == ROUTE_PROVISIONAL


def test_pending_review_in_0_60_to_0_85_band() -> None:
    route = recommend_route(blocked=False, claims=(_claim(confidence=0.60),))
    assert route.recommendation == ROUTE_PENDING_REVIEW
    assert recommend_route(blocked=False, claims=(_claim(confidence=0.84),)).recommendation == (
        ROUTE_PENDING_REVIEW
    )


def test_needs_more_context_below_0_60() -> None:
    route = recommend_route(blocked=False, claims=(_claim(confidence=0.59),))
    assert route.recommendation == ROUTE_NEEDS_MORE_CONTEXT


def test_high_conflict_always_review_even_if_aggregate_high() -> None:
    route = recommend_route(
        blocked=False,
        claims=(_claim(confidence=0.95),),
        conflicts=({"severity": "HIGH", "reason": "VERIFIED_VS_PROPOSAL"},),
    )
    assert route.recommendation == ROUTE_PENDING_REVIEW
    assert route.reason_code == "HIGH_CONFLICT"


def test_restricted_and_high_risk_pii_block_provisional() -> None:
    restricted = recommend_route(
        blocked=False,
        claims=(_claim(confidence=0.92, claim_type="SENSITIVITY", value="RESTRICTED"),),
        evidence=({"claim_id": "c1", "evidence_kind": "RULE_SIGNAL"},),
    )
    assert restricted.recommendation == ROUTE_PENDING_REVIEW
    pii = recommend_route(
        blocked=False,
        claims=(
            _claim(
                confidence=0.90,
                claim_type="PII",
                value="employee identifier",
            ),
        ),
        evidence=({"claim_id": "c1", "evidence_kind": "RULE_SIGNAL"},),
    )
    assert pii.recommendation == ROUTE_PENDING_REVIEW


def test_high_confidence_without_valid_evidence_is_not_provisional() -> None:
    route = recommend_route(blocked=False, claims=(_claim(confidence=0.90),), evidence=())
    assert route.recommendation == ROUTE_PENDING_REVIEW
    assert route.reason_code == "MISSING_EVIDENCE"


def test_safety_block_is_blocked_route() -> None:
    route = recommend_route(blocked=True, blocked_reason="CREDENTIAL_LIKE_FIELD", claims=())
    assert route.recommendation == ROUTE_BLOCKED


def test_weak_claim_drives_route_not_summary() -> None:
    route = recommend_route(
        blocked=False,
        claims=(
            _claim(confidence=0.91, claim_id="strong"),
            _claim(confidence=0.41, claim_id="weak"),
        ),
    )
    assert route.recommendation == ROUTE_NEEDS_MORE_CONTEXT
