"""Advisory assessments that keep fact, policy and conclusion separate."""

from dataclasses import dataclass

from .conditions import Condition, TruthValue


@dataclass(frozen=True, slots=True)
class DerivedAssessment:
    assessment_id: str
    fact_ids: tuple[str, ...]
    policy_ids: tuple[str, ...]
    condition: Condition
    conclusion_code: str
    advisory: bool = True

    def __post_init__(self) -> None:
        if not self.assessment_id or not self.fact_ids or not self.policy_ids:
            raise ValueError("assessment requires exact facts and policies")
        if not self.conclusion_code:
            raise ValueError("assessment conclusion code is required")
        if not self.advisory:
            raise ValueError("M06 assessments are always advisory")

    @property
    def truth_value(self) -> TruthValue:
        return self.condition.evaluate()


__all__ = ["DerivedAssessment"]
