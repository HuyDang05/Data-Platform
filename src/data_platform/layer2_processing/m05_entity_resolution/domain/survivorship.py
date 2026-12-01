"""Deterministic source-attributed field survivorship."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AttributeEvidence:
    evidence_id: str
    trust_rank: int
    valid_from_ordinal: int
    member_id: str


@dataclass(frozen=True, slots=True)
class SurvivingAttribute:
    selected: AttributeEvidence
    alternatives: tuple[AttributeEvidence, ...]
    rule_version: str


def select_attribute(
    evidence: tuple[AttributeEvidence, ...], *, rule_version: str = "1"
) -> SurvivingAttribute:
    if not evidence:
        raise ValueError("evidence is required")
    ordered = tuple(
        sorted(
            evidence,
            key=lambda item: (
                -item.trust_rank,
                -item.valid_from_ordinal,
                item.member_id,
                item.evidence_id,
            ),
        )
    )
    return SurvivingAttribute(ordered[0], ordered[1:], rule_version)


__all__ = ["AttributeEvidence", "SurvivingAttribute", "select_attribute"]
