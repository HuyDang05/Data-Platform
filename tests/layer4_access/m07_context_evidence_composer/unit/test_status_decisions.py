from data_platform.layer4_access.m07_context_evidence_composer.domain import DecisionInputs, decide


def test_guard_precedence_and_honest_empty_status() -> None:
    assert decide(DecisionInputs(policy_ok=False))[1] == "POLICY_CONCEAL_REQUIRED"
    assert decide(DecisionInputs(integrity_ok=False))[1] == "INTEGRITY_REJECTED"
    assert decide(DecisionInputs(deadline_ok=False))[1] == "DEADLINE_EXCEEDED"
    assert decide(DecisionInputs(required_blocked=True))[1] == "REQUIRED_DEPENDENCY_BLOCKED"
    assert decide(DecisionInputs()) == ("NO_MATCH", "COMPOSED")


def test_partial_requires_supported_content_and_optional_degradation() -> None:
    value = DecisionInputs(any_admissible=True, any_supported=True, optional_degraded=True)
    assert decide(value) == ("PARTIAL", "COMPOSED")
