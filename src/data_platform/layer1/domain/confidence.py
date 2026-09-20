"""Claim-level confidence: weighted sum, missing=0, no-evidence cap, score bands."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

RULE_WEIGHT = 0.30
GLOSSARY_WEIGHT = 0.25
DOCUMENT_WEIGHT = 0.25
LLM_WEIGHT = 0.20
NO_EVIDENCE_CAP = 0.49
REVIEW_MIN = 0.60
PROVISIONAL_MIN = 0.85
VALID_EVIDENCE_KINDS = frozenset({"RULE_SIGNAL", "GLOSSARY_TERM", "CONTEXT_CHUNK"})


def weighted_confidence(
    *,
    rule: float = 0.0,
    glossary: float = 0.0,
    document: float = 0.0,
    llm_self: float = 0.0,
) -> float:
    """Components are already weight * score; missing components stay 0."""
    return round(rule + glossary + document + llm_self, 4)


def confidence_band(value: float) -> str:
    if value < REVIEW_MIN:
        return "NEEDS_MORE_CONTEXT"
    if value < PROVISIONAL_MIN:
        return "PENDING_REVIEW"
    return "PROVISIONAL_CANDIDATE"


def has_valid_evidence(
    claim_id: object,
    evidence: Sequence[Mapping[str, object]],
) -> bool:
    key = str(claim_id)
    return any(
        str(item.get("claim_id")) == key
        and str(item.get("evidence_kind")) in VALID_EVIDENCE_KINDS
        for item in evidence
    )


def finalize_claim_confidence(
    claim: dict[str, object],
    *,
    has_evidence: bool,
) -> dict[str, object]:
    breakdown = dict(claim.get("confidence_breakdown") or {})  # type: ignore[arg-type]
    raw = weighted_confidence(
        rule=float(breakdown.get("rule") or 0.0),
        glossary=float(breakdown.get("glossary") or 0.0),
        document=float(breakdown.get("document") or 0.0),
        llm_self=float(breakdown.get("llm_self") or 0.0),
    )
    value = min(max(raw, 0.0), 1.0)
    cap: str | None = None
    if not has_evidence:
        cap = "NO_EVIDENCE"
        value = min(value, NO_EVIDENCE_CAP)
    breakdown["cap_applied"] = cap
    claim["confidence_breakdown"] = breakdown
    claim["confidence"] = value
    return claim


def finalize_claims(
    claims: list[dict[str, object]],
    evidence: Sequence[Mapping[str, object]],
) -> None:
    for claim in claims:
        finalize_claim_confidence(
            claim,
            has_evidence=has_valid_evidence(claim["claim_id"], evidence),
        )


def summary_confidence(claims: Sequence[Mapping[str, object]]) -> float | None:
    if not claims:
        return None
    return round(max(float(item.get("confidence") or 0.0) for item in claims), 4)
