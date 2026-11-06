from dataclasses import dataclass

from data_platform.layer2.quality_review.domain.quality import GateOutcome, decide_gate
from data_platform.layer2.quality_review.domain.results import RuleResult
from data_platform.layer2.quality_review.domain.scoring import final_content_score, score_group


@dataclass(frozen=True, slots=True)
class EvaluationOutput:
    group_scores: tuple[int, ...]
    content_score_bp: int
    gate: GateOutcome


def evaluate(
    groups: tuple[tuple[RuleResult, ...], ...],
    *,
    mandatory_review: bool = False,
    producer_accepted: bool = True,
    pending_owner_effects: bool = False,
) -> EvaluationOutput:
    scored = tuple(score_group(group).group_score_bp for group in groups)
    content = final_content_score(scored)
    results = tuple(item for group in groups for item in group)
    return EvaluationOutput(
        scored,
        content,
        decide_gate(
            results=results,
            content_score_bp=content,
            mandatory_review=mandatory_review,
            producer_accepted=producer_accepted,
            pending_owner_effects=pending_owner_effects,
        ),
    )


__all__ = ["EvaluationOutput", "evaluate"]
