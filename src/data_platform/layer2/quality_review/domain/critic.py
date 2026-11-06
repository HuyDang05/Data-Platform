"""Bounded critic findings are proposals, never authority."""

from dataclasses import dataclass

ALLOWED_KINDS = frozenset(
    {
        "UNSUPPORTED_CLAIM",
        "MISSING_CONDITION",
        "NEGATION_MISMATCH",
        "TEMPORAL_CONFLICT",
        "RELATION_MISMATCH",
    }
)


@dataclass(frozen=True, slots=True)
class CriticBudget:
    calls_in_generation: int
    calls_in_journey: int

    def allows_call(self) -> bool:
        return self.calls_in_generation < 3 and self.calls_in_journey < 6


@dataclass(frozen=True, slots=True)
class CriticFinding:
    target_id: str
    rule_id: str
    kind: str
    evidence_refs: tuple[str, ...]
    explanation: str

    def validate(
        self, known_targets: set[str], known_rules: set[str], known_evidence: set[str]
    ) -> bool:
        return (
            self.target_id in known_targets
            and self.rule_id in known_rules
            and self.kind in ALLOWED_KINDS
            and bool(self.evidence_refs)
            and set(self.evidence_refs) <= known_evidence
        )


__all__ = ["ALLOWED_KINDS", "CriticBudget", "CriticFinding"]
