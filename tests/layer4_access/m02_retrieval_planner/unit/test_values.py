import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError
from data_platform.layer4_access.m02_retrieval_planner.domain.values import (
    EntityKind,
    EvidenceRequirement,
    ExactAnchor,
    QueryKind,
    QueryMode,
    QuerySemantics,
    SelectorMode,
    SnapshotBinding,
    validate_bindings,
)


def test_anchored_query_requires_verified_identity() -> None:
    with pytest.raises(ValueError):
        QuerySemantics(QueryKind.EXACT_ENTITY, QueryMode.STRUCTURED, EvidenceRequirement.FACT_ONLY)
    anchor = ExactAnchor(EntityKind.ORDER, "order-1", "sales")
    value = QuerySemantics(
        QueryKind.EXACT_ENTITY, QueryMode.STRUCTURED, EvidenceRequirement.FACT_ONLY, anchor
    )
    assert value.anchor == anchor


def test_binding_equality_and_scope_validation() -> None:
    binding = SnapshotBinding(
        "b", "org", "sales", SelectorMode.CURRENT, "m", 1, "a" * 64, "r", "b" * 64, "h"
    )
    assert binding == binding
    with pytest.raises(PlannerError):
        validate_bindings("other", (binding,))
