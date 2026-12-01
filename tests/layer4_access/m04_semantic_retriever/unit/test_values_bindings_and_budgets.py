import pytest

from data_platform.layer4_access.m04_semantic_retriever.domain.bindings import (
    FilterCapabilityDecision,
    ProofState,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import ExecutionBudget
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.m02_plan import (
    to_execution_context,
)
from tests.layer4_access.support.semantic_retriever_support import make_request


def test_request_maps_to_exact_current_binding_and_finite_budget() -> None:
    context, capabilities = to_execution_context(make_request())
    assert context.binding.mode == "CURRENT"
    assert context.binding.projection_version == 12
    assert context.binding.receipt_id == "receipt-001"
    assert context.budget.candidate_depth == 50
    assert context.budget.top_k == 10
    assert capabilities[next(iter(capabilities))].state == "AVAILABLE"


@pytest.mark.parametrize("depth,top_k", [(0, 1), (51, 1), (5, 6), (20, 21)])
def test_budget_rejects_unbounded_or_inverted_values(depth: int, top_k: int) -> None:
    with pytest.raises(ValueError):
        ExecutionBudget(depth, top_k, 100, 1, "EXACT")


@pytest.mark.parametrize(
    "state,supported",
    [
        ("SUPPORTED_PRE_RANK", True),
        ("UNSUPPORTED", False),
        ("UNPROVEN", False),
        ("NOT_READY", False),
    ],
)
def test_every_filter_proof_state_is_explicit(state: str, supported: bool) -> None:
    context, _ = to_execution_context(make_request(proof_state=state))
    decision = FilterCapabilityDecision.evaluate(context.filter_proofs)
    assert decision.supported is supported
    assert all(item.state is ProofState(state) for item in context.filter_proofs)


def test_cross_tenant_binding_fails_before_ports() -> None:
    value = make_request().model_dump(mode="json")
    value["binding"]["organization_id"] = "other-org"
    with pytest.raises(ValueError):
        type(make_request()).model_validate(value)
