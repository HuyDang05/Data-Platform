import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import (
    BudgetExceeded,
    InvariantViolation,
)
from data_platform.layer4_access.m01_unified_access.domain.outcomes import (
    BranchOutcome,
    BranchState,
    ComposedOutcome,
    EvidenceRef,
    Requirement,
    ResultProjection,
    aggregate_status,
)


def test_optional_failure_is_partial_but_required_failure_is_not() -> None:
    assert (
        aggregate_status(
            (
                BranchOutcome("required", Requirement.REQUIRED, BranchState.SUCCEEDED, 1),
                BranchOutcome("optional", Requirement.OPTIONAL, BranchState.FAILED),
            ),
            evidence_complete=True,
        )
        == "PARTIAL"
    )
    with pytest.raises(InvariantViolation):
        aggregate_status(
            (BranchOutcome("required", Requirement.REQUIRED, BranchState.FAILED),),
            evidence_complete=True,
        )


def test_composed_outcome_preserves_evidence_and_enforces_size() -> None:
    value = ComposedOutcome(
        status="ANSWERED",
        results=(ResultProjection("r1", {"safe": "value"}, ("e1",)),),
        evidence=(EvidenceRef("e1"),),
        masked_fields=("secret",),
    )
    value.require_size(1024)
    with pytest.raises(BudgetExceeded):
        value.require_size(10)
    with pytest.raises(InvariantViolation, match="missing evidence"):
        ComposedOutcome(
            status="ANSWERED",
            results=(ResultProjection("r1", {}, ("missing",)),),
            evidence=(),
        )
