"""Weighted confidence, missing components stay 0, no-evidence cap, 0.60/0.85 bands."""

from __future__ import annotations

from data_platform.layer1.domain.confidence import (
    DOCUMENT_WEIGHT,
    GLOSSARY_WEIGHT,
    LLM_WEIGHT,
    NO_EVIDENCE_CAP,
    RULE_WEIGHT,
    confidence_band,
    finalize_claim_confidence,
    summary_confidence,
    weighted_confidence,
)


def test_full_components_sum_to_one() -> None:
    assert (
        weighted_confidence(
            rule=RULE_WEIGHT,
            glossary=GLOSSARY_WEIGHT,
            document=DOCUMENT_WEIGHT,
            llm_self=LLM_WEIGHT,
        )
        == 1.0
    )


def test_missing_component_stays_zero_without_redistribution() -> None:
    score = weighted_confidence(rule=RULE_WEIGHT, document=DOCUMENT_WEIGHT, llm_self=LLM_WEIGHT)
    assert score == 0.75
    assert score != 1.0


def test_no_evidence_caps_at_0_49() -> None:
    claim: dict[str, object] = {
        "claim_id": "c1",
        "confidence": 0.9,
        "confidence_breakdown": {
            "rule": 0.30,
            "glossary": 0.25,
            "document": 0.25,
            "llm_self": 0.20,
            "cap_applied": None,
        },
    }
    finalize_claim_confidence(claim, has_evidence=False)
    assert claim["confidence"] == NO_EVIDENCE_CAP
    breakdown = claim["confidence_breakdown"]
    assert isinstance(breakdown, dict)
    assert breakdown["cap_applied"] == "NO_EVIDENCE"


def test_valid_evidence_is_not_capped() -> None:
    claim: dict[str, object] = {
        "claim_id": "c1",
        "confidence": 0.0,
        "confidence_breakdown": {
            "rule": 0.30,
            "glossary": 0.25,
            "document": 0.0,
            "llm_self": 0.0,
            "cap_applied": None,
        },
    }
    finalize_claim_confidence(claim, has_evidence=True)
    assert claim["confidence"] == 0.55
    breakdown = claim["confidence_breakdown"]
    assert isinstance(breakdown, dict)
    assert breakdown["cap_applied"] is None


def test_boundaries_0_60_and_0_85() -> None:
    assert confidence_band(0.59) == "NEEDS_MORE_CONTEXT"
    assert confidence_band(0.60) == "PENDING_REVIEW"
    assert confidence_band(0.84) == "PENDING_REVIEW"
    assert confidence_band(0.85) == "PROVISIONAL_CANDIDATE"


def test_summary_does_not_replace_weak_claim() -> None:
    claims = (
        {"confidence": 0.91},
        {"confidence": 0.41},
    )
    assert summary_confidence(claims) == 0.91
    assert float(claims[1]["confidence"]) == 0.41
