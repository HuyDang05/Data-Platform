import pytest

from data_platform.layer2.semantic_enrichment.domain.invocations import InvocationBudget
from data_platform.layer2.semantic_enrichment.infrastructure.model.bounded_runner import (
    BoundedModelRunner,
)


def test_token_lookup_call_and_worker_bounds_fail_explicitly() -> None:
    with pytest.raises(Exception, match="BUDGET_EXCEEDED"):
        InvocationBudget().reserve(input_tokens=4097, output_tokens=1, evidence_lookups=1)
    with pytest.raises(ValueError, match="between one and four"):
        BoundedModelRunner(None, maximum_calls=5)
