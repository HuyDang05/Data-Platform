"""Pure QUALITY-1 calculations."""

from collections import defaultdict
from dataclasses import dataclass

from .errors import QualityConfigurationError, QualityTechnicalError
from .results import RuleResult, RuleStatus
from .rules import Dimension

DIMENSION_WEIGHTS = {
    Dimension.COMPLETENESS: 15,
    Dimension.VALIDITY_SCHEMA: 15,
    Dimension.CONSISTENCY_REFERENTIAL: 15,
    Dimension.UNIQUENESS: 5,
    Dimension.TIMELINESS: 5,
    Dimension.EVIDENCE_SUPPORT: 25,
    Dimension.LINEAGE: 10,
    Dimension.POLICY_CONFIDENCE: 10,
}


def result_score(result: RuleResult) -> int | None:
    if result.status == RuleStatus.NOT_APPLICABLE:
        return None
    if result.status == RuleStatus.ERROR:
        raise QualityTechnicalError("rule execution failed")
    if result.expected_count is not None:
        if result.expected_count == 0:
            raise QualityTechnicalError("unknown or empty denominator")
        if result.valid_count is None or not 0 <= result.valid_count <= result.expected_count:
            raise QualityTechnicalError("invalid ratio counts")
        return 10000 * result.valid_count // result.expected_count
    if result.score_bp is not None:
        return result.score_bp
    return {RuleStatus.PASS: 10000, RuleStatus.WARN: 5000, RuleStatus.FAIL: 0}[result.status]


@dataclass(frozen=True, slots=True)
class QualityScore:
    dimension_scores: dict[Dimension, int]
    group_score_bp: int


def score_group(results: tuple[RuleResult, ...]) -> QualityScore:
    if not results:
        raise QualityConfigurationError("empty applicable rule bundle")
    by_dimension: dict[Dimension, list[tuple[int, int]]] = defaultdict(list)
    for item in results:
        score = result_score(item)
        if score is not None:
            by_dimension[item.rule.dimension].append((score, item.rule.weight))
    if not by_dimension:
        raise QualityConfigurationError("all rules are not applicable")
    dimensions = {
        dimension: sum(score * weight for score, weight in values)
        // sum(weight for _, weight in values)
        for dimension, values in by_dimension.items()
    }
    total_weight = sum(DIMENSION_WEIGHTS[item] for item in dimensions)
    group = sum(dimensions[item] * DIMENSION_WEIGHTS[item] for item in dimensions) // total_weight
    return QualityScore(dimensions, group)


def final_content_score(group_scores: tuple[int, ...]) -> int:
    if not group_scores:
        raise QualityConfigurationError("no included group")
    return min(group_scores)


__all__ = [
    "DIMENSION_WEIGHTS",
    "QualityScore",
    "final_content_score",
    "result_score",
    "score_group",
]
