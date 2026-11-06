from data_platform.layer2.quality_review.domain.quality import can_adjudicate
from data_platform.layer2.quality_review.domain.results import RuleResult


def adjudicate(result: RuleResult, reviewer_role: str, evidence_refs: tuple[str, ...]) -> bool:
    return bool(reviewer_role and evidence_refs and can_adjudicate(result))


__all__ = ["adjudicate"]
