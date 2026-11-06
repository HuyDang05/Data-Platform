import pytest

from data_platform.layer2.semantic_enrichment.domain.errors import SemanticDomainError
from data_platform.layer2.semantic_enrichment.domain.invocations import InvocationBudget


def test_t06_14_retries_count_and_budget_never_resets() -> None:
    budget = InvocationBudget()
    for _ in range(3):
        budget = budget.reserve(input_tokens=4096, output_tokens=1024, evidence_lookups=2)
    assert budget.agent_calls == 3
    assert budget.evidence_lookups == 6
    with pytest.raises(SemanticDomainError, match="BUDGET_EXCEEDED"):
        budget.reserve(input_tokens=1, output_tokens=1, evidence_lookups=0)
