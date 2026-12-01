import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.capabilities import (
    Capability,
    CapabilityModality,
    CapabilityState,
)
from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError, ReasonCode
from data_platform.layer4_access.m02_retrieval_planner.domain.filters import FilterSet
from data_platform.layer4_access.m02_retrieval_planner.domain.rules import select_rules
from data_platform.layer4_access.m02_retrieval_planner.domain.values import (
    EvidenceRequirement,
    QueryKind,
    QueryMode,
    QuerySemantics,
    SelectorMode,
    SnapshotBinding,
    VersionRef,
)


def fixtures() -> tuple[SnapshotBinding, tuple[Capability, ...], FilterSet]:
    binding = SnapshotBinding(
        "b", "o", "s", SelectorMode.CURRENT, "m", 1, "a" * 64, "r", "b" * 64, "h"
    )
    base = dict(
        scope_key="s",
        state=CapabilityState.AVAILABLE,
        producer=VersionRef("p", 1, "a" * 64),
        supported_dimensions=frozenset(),
        selector_modes=frozenset({SelectorMode.CURRENT}),
    )
    lexical = Capability(
        modality=CapabilityModality.LEXICAL, profile_root="a" * 64, vocabulary_root="b" * 64, **base
    )
    dense = Capability(
        modality=CapabilityModality.DENSE,
        profile_root="a" * 64,
        model_id="m",
        model_revision="r",
        **base,
    )
    return binding, (lexical, dense), FilterSet()


def test_auto_selects_stable_hybrid_when_both_profiles_are_ready() -> None:
    binding, capabilities, filters = fixtures()
    query = QuerySemantics(
        QueryKind.RELEVANT_TEXT,
        QueryMode.AUTO,
        EvidenceRequirement.DISCOVERY_ONLY,
        query_checksum="a" * 64,
    )
    result = select_rules(query, (binding,), capabilities, filters)
    assert [item.modality.value for item in result.drafts] == ["LEXICAL", "DENSE"]


def test_explicit_hybrid_does_not_degrade() -> None:
    binding, capabilities, filters = fixtures()
    query = QuerySemantics(
        QueryKind.RELEVANT_TEXT,
        QueryMode.HYBRID,
        EvidenceRequirement.DISCOVERY_ONLY,
        query_checksum="a" * 64,
    )
    with pytest.raises(PlannerError) as caught:
        select_rules(query, (binding,), capabilities[:1], filters)
    assert caught.value.code == ReasonCode.UNSUPPORTED_CAPABILITY
