from __future__ import annotations

from dataclasses import replace

import pytest

from data_platform.layer4_access.m03_structured_retriever.domain.errors import RetrievalStatus
from data_platform.layer4_access.m03_structured_retriever.domain.execution import (
    ExecutionContext,
    ExecutionState,
    FailureBehavior,
    Necessity,
)
from data_platform.layer4_access.m03_structured_retriever.domain.values import (
    ExecutionBudget,
    FullSnapshotBinding,
    StructuredDirective,
    VersionRef,
)

SHA = "a" * 64


def binding() -> FullSnapshotBinding:
    return FullSnapshotBinding(
        "binding-1",
        "org-1",
        "scope-1",
        "CURRENT",
        "manifest-1",
        1,
        SHA,
        "receipt-1",
        SHA,
        1,
    )


@pytest.mark.unit
def test_full_binding_budget_and_directive_invariants() -> None:
    assert binding().projection_version == 1
    assert ExecutionBudget(1000, 10).effective_limit(100, 7) == 7
    assert StructuredDirective("GET_ENTITY", {"entity_id": "customer-C"}).query_kind == "GET_ENTITY"
    with pytest.raises(ValueError):
        StructuredDirective("ARBITRARY_SQL", {})
    with pytest.raises(ValueError):
        ExecutionBudget(0, 10)


@pytest.mark.unit
def test_execution_context_enforces_necessity_and_state_transitions() -> None:
    context = ExecutionContext(
        request_id="request-1",
        correlation_id="corr-1",
        plan_id="plan-1",
        step_id="step-1",
        policy=VersionRef("policy", "1", SHA),
        binding=binding(),
        directive=StructuredDirective("GET_ENTITY", {"entity_id": "customer-C"}),
        budget=ExecutionBudget(1000, 10),
        necessity=Necessity.REQUIRED,
        on_failure=FailureBehavior.FAIL_PLAN,
    )
    assert (
        context.transition(ExecutionState.CONTEXT_VALIDATED).state
        == ExecutionState.CONTEXT_VALIDATED
    )
    assert context.terminal(RetrievalStatus.ACCESS_DENIED).state == ExecutionState.TERMINAL
    with pytest.raises(ValueError):
        replace(context, on_failure=FailureBehavior.EMIT_PARTIAL_WARNING)


@pytest.mark.unit
def test_initial_profile_forbids_cursor() -> None:
    with pytest.raises(ValueError):
        ExecutionBudget(1000, 10, cursor="opaque")


@pytest.mark.unit
@pytest.mark.parametrize(
    ("kind", "params"),
    [
        ("GET_ENTITY", {"entity_id": "entity-1"}),
        ("LIST_RECORDS", {"collection": "orders", "business_key": "O-1"}),
        ("LIST_FACTS", {"subject_id": "entity-1"}),
        ("LIST_DOCUMENT_ELEMENTS", {"document_id": "doc-1"}),
        ("LIST_MEMBERS", {"entity_id": "entity-1"}),
        ("LIST_RELATIONS", {"entity_id": "entity-1", "direction": "OUTBOUND"}),
    ],
)
def test_all_six_structured_directive_shapes(kind: str, params: dict[str, object]) -> None:
    assert StructuredDirective(kind, params).query_kind.value == kind
