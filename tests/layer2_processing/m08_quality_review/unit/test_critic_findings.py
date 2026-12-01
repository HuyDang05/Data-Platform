import pytest

from data_platform.layer2_processing.m08_quality_review.domain.critic import (
    CriticBudget,
    CriticFinding,
)

pytestmark = pytest.mark.unit


def test_hallucinated_finding_is_discarded_and_valid_finding_is_only_a_proposal() -> None:
    finding = CriticFinding("target", "QR-004", "UNSUPPORTED_CLAIM", ("ev",), "proposal")
    assert finding.validate({"target"}, {"QR-004"}, {"ev"})
    assert not finding.validate({"other"}, {"QR-004"}, {"ev"})
    assert not CriticFinding("target", "QR-004", "MADE_UP", ("ev",), "x").validate(
        {"target"}, {"QR-004"}, {"ev"}
    )


def test_critic_budget_is_bounded_per_generation_and_journey() -> None:
    assert CriticBudget(2, 5).allows_call()
    assert not CriticBudget(3, 1).allows_call()
    assert not CriticBudget(1, 6).allows_call()
