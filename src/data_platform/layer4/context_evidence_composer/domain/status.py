"""Honest content status and execution disposition decisions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DecisionInputs:
    policy_ok: bool = True
    integrity_ok: bool = True
    deadline_ok: bool = True
    required_blocked: bool = False
    ambiguous: bool = False
    any_admissible: bool = False
    any_supported: bool = False
    optional_degraded: bool = False


def decide(inputs: DecisionInputs) -> tuple[str, str]:
    if not inputs.policy_ok:
        return "NOT_APPLICABLE", "POLICY_CONCEAL_REQUIRED"
    if not inputs.integrity_ok:
        return "NOT_APPLICABLE", "INTEGRITY_REJECTED"
    if not inputs.deadline_ok:
        return "NOT_APPLICABLE", "DEADLINE_EXCEEDED"
    if inputs.required_blocked:
        return "NOT_APPLICABLE", "REQUIRED_DEPENDENCY_BLOCKED"
    if inputs.ambiguous:
        return "NEEDS_DISAMBIGUATION", "COMPOSED"
    if not inputs.any_admissible:
        return "NO_MATCH", "COMPOSED"
    if not inputs.any_supported:
        return "INSUFFICIENT_EVIDENCE", "COMPOSED"
    if inputs.optional_degraded:
        return "PARTIAL", "COMPOSED"
    return "ANSWERED", "COMPOSED"


__all__ = ["DecisionInputs", "decide"]
