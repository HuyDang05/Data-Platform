import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m04_semantic_retriever.public.v1 import (
    BranchOutcomeV1,
    SafeErrorV1,
    SemanticRetrievalResultV1,
)
from tests.layer4_access.support.semantic_retriever_support import A, C


def _base(status: str) -> dict[str, object]:
    return {
        "request_id": "request-001",
        "correlation_id": "correlation-001",
        "organization_id": "org-acme",
        "plan_id": "plan-001",
        "status": status,
        "requested_mode": "LEXICAL",
        "executed_mode": "LEXICAL",
        "policy_checksum": C,
        "binding_ref": "binding-001",
        "profile_roots": [A],
        "candidates": [],
        "branch_outcomes": [
            BranchOutcomeV1(
                modality="LEXICAL", status="FAILED", attempt_count=0, search_call_count=0
            )
        ],
        "search_call_count": 0,
    }


@pytest.mark.parametrize(
    "status",
    [
        "DENIED",
        "NOT_READY",
        "FAILED",
        "PROFILE_MISMATCH",
        "VISIBILITY_MISMATCH",
        "QUERY_INVALID",
        "TENANT_MISMATCH",
        "POLICY_FILTER_UNSUPPORTED",
        "INTEGRITY_MISMATCH",
        "DEADLINE_EXCEEDED",
        "BUDGET_EXHAUSTED",
        "CANCELLED",
    ],
)
def test_failure_states_require_safe_error_and_are_not_no_match(status: str) -> None:
    values = _base(status)
    values["error"] = SafeErrorV1(
        code="L4-M04-DEPENDENCY-FAILURE", retryable=False, safe_message="safe failure"
    )
    result = SemanticRetrievalResultV1.model_validate(values)
    assert result.status != "NO_MATCH"


def test_no_match_cannot_carry_error_or_candidate() -> None:
    values = _base("NO_MATCH")
    values["branch_outcomes"] = [
        BranchOutcomeV1(modality="LEXICAL", status="OK", attempt_count=1, search_call_count=1)
    ]
    values["search_call_count"] = 1
    SemanticRetrievalResultV1.model_validate(values)
    values["error"] = SafeErrorV1(
        code="L4-M04-DEPENDENCY-FAILURE", retryable=False, safe_message="safe failure"
    )
    with pytest.raises(ValidationError):
        SemanticRetrievalResultV1.model_validate(values)
