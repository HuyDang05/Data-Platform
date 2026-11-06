"""Compute advisory temporal assessments."""

from data_platform.layer2.semantic_enrichment.domain.assessments import DerivedAssessment
from data_platform.layer2.semantic_enrichment.domain.conditions import Condition


class ComputeAssessment:
    def __call__(
        self,
        *,
        assessment_id: str,
        fact_ids: tuple[str, ...],
        policy_ids: tuple[str, ...],
        condition: Condition,
        true_conclusion: str,
        false_conclusion: str,
        unknown_conclusion: str,
    ) -> DerivedAssessment:
        conclusion = {
            "TRUE": true_conclusion,
            "FALSE": false_conclusion,
            "UNKNOWN": unknown_conclusion,
        }[condition.evaluate().value]
        return DerivedAssessment(
            assessment_id,
            fact_ids,
            policy_ids,
            condition,
            conclusion,
        )


__all__ = ["ComputeAssessment"]
